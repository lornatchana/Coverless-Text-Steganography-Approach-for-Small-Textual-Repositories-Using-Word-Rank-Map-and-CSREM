import os
import re
import ast
import csv
import shutil
import random
import io
import contextlib

import matplotlib.pyplot as plt

import main as stegomain


# ============================================================
# CONFIGURATION
# ============================================================

ORIGINAL_DIRECTORY = "public directory1"

SECRET_MESSAGE = "please tell me who is john to you"

KEY_T = 10
FIRST_THRESHOLD_S1 = 2

PERTURBATION_LEVELS = [0, 1, 5, 10, 20]

PERTURBATION_TYPES = [
    "deletion",
    "addition",
    "replacement",
]

# Pour la version finale de l'article : 50
N_TRIALS = 50

RANDOM_SEED = 2026

OUTPUT_DIRECTORY = "robustness_outputs"

DETAIL_RESULTS_FILE = os.path.join(
    OUTPUT_DIRECTORY,
    "robustness_public_directory_results.csv"
)

SUMMARY_RESULTS_FILE = os.path.join(
    OUTPUT_DIRECTORY,
    "robustness_public_directory_summary.csv"
)

FIGURE_PDF = os.path.join(
    OUTPUT_DIRECTORY,
    "robustness_public_directory_perturbation.pdf"
)

FIGURE_PNG = os.path.join(
    OUTPUT_DIRECTORY,
    "robustness_public_directory_perturbation.png"
)

TEMP_ROOT = os.path.join(
    OUTPUT_DIRECTORY,
    "temporary_perturbed_directories"
)


LABEL_STEGO_DEFAULT = {
    (3, 1): "you",
    (4, 2): "see",
    (5, 3): "of",
}


# ============================================================
# BASIC HELPERS
# ============================================================

def normalize_words(text):
    return re.findall(r"\w+", str(text).lower())


def normalize_message(message):
    return " ".join(normalize_words(message))


def reset_objects(directory):
    """
    Recreates exactly the same Hiding / Extraction objects
    used by the existing implementation.

    No existing function is modified.
    """

    stegomain.directory = directory

    stegomain.new_hiding = stegomain.Hiding(
        directory,
        label_stego=LABEL_STEGO_DEFAULT
    )

    stegomain.new_extraction = stegomain.Extraction(
        directory,
        label_stego=LABEL_STEGO_DEFAULT
    )

    stegomain.new_ascii = stegomain.Ascii_transform(
        situation="ok"
    )


def patch_experimental_input(secret_message, key, threshold):
    """
    Automates only the experimental input.

    It does not change the hiding or extraction algorithms.
    """

    secret_words = normalize_words(secret_message)

    def experimental_get_secret_and_threshold(number_of_word):
        return key, threshold, secret_words.copy()

    stegomain.new_hiding.get_secret_and_threshold = (
        experimental_get_secret_and_threshold
    )


# ============================================================
# READ / WRITE PUBLIC DIRECTORY
# ============================================================

def get_text_files(directory):

    files = []

    for filename in os.listdir(directory):

        path = os.path.join(directory, filename)

        if (
            os.path.isfile(path)
            and filename.lower().endswith(".txt")
        ):
            files.append(path)

    return sorted(files)


def read_file_words(path):

    with open(
        path,
        "r",
        encoding="utf-8",
        errors="ignore"
    ) as f:
        return f.read().split()


def write_file_words(path, words):

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as f:
        f.write(" ".join(words))


def count_directory_words(directory):

    total = 0

    for path in get_text_files(directory):
        total += len(read_file_words(path))

    return total


def directory_vocabulary(directory):

    vocabulary = []

    for path in get_text_files(directory):
        vocabulary.extend(read_file_words(path))

    return vocabulary


# ============================================================
# DIRECTORY PERTURBATIONS
# ============================================================

def perturb_delete_words(directory, percentage, rng):
    """
    Randomly deletes percentage% of all word occurrences.
    """

    files = get_text_files(directory)

    locations = []

    file_contents = {}

    for path in files:

        words = read_file_words(path)
        file_contents[path] = words

        for index in range(len(words)):
            locations.append((path, index))

    n_changes = round(
        len(locations) * percentage / 100
    )

    if n_changes == 0:
        return 0

    selected = rng.sample(
        locations,
        min(n_changes, len(locations))
    )

    by_file = {}

    for path, index in selected:
        by_file.setdefault(path, []).append(index)

    for path, indices in by_file.items():

        words = file_contents[path]

        # Reverse order avoids index shifts
        for index in sorted(indices, reverse=True):
            del words[index]

        write_file_words(path, words)

    return len(selected)


def perturb_add_words(directory, percentage, rng):
    """
    Adds existing vocabulary words at random positions.

    Existing words are used deliberately because additions
    must be capable of changing word frequencies and ranks.
    """

    files = get_text_files(directory)

    vocabulary = directory_vocabulary(directory)

    initial_total = len(vocabulary)

    n_changes = round(
        initial_total * percentage / 100
    )

    if n_changes == 0:
        return 0

    if not vocabulary:
        return 0

    file_contents = {
        path: read_file_words(path)
        for path in files
    }

    for _ in range(n_changes):

        target_file = rng.choice(files)

        words = file_contents[target_file]

        added_word = rng.choice(vocabulary)

        position = rng.randint(
            0,
            len(words)
        )

        words.insert(
            position,
            added_word
        )

    for path, words in file_contents.items():
        write_file_words(path, words)

    return n_changes


def perturb_replace_words(directory, percentage, rng):
    """
    Replaces random word occurrences by other words already
    present in the public-directory vocabulary.
    """

    files = get_text_files(directory)

    vocabulary = directory_vocabulary(directory)

    locations = []

    file_contents = {}

    for path in files:

        words = read_file_words(path)

        file_contents[path] = words

        for index in range(len(words)):
            locations.append((path, index))

    n_changes = round(
        len(locations) * percentage / 100
    )

    if n_changes == 0:
        return 0

    if not vocabulary:
        return 0

    selected = rng.sample(
        locations,
        min(n_changes, len(locations))
    )

    for path, index in selected:

        old_word = file_contents[path][index]

        new_word = old_word

        # Avoid replacing by exactly the same word
        attempts = 0

        while (
            new_word == old_word
            and attempts < 20
        ):
            new_word = rng.choice(vocabulary)
            attempts += 1

        file_contents[path][index] = new_word

    for path, words in file_contents.items():
        write_file_words(path, words)

    return len(selected)


def perturb_directory(
    directory,
    perturbation_type,
    percentage,
    seed
):

    rng = random.Random(seed)

    if percentage == 0:
        return 0

    if perturbation_type == "deletion":

        return perturb_delete_words(
            directory,
            percentage,
            rng
        )

    elif perturbation_type == "addition":

        return perturb_add_words(
            directory,
            percentage,
            rng
        )

    elif perturbation_type == "replacement":

        return perturb_replace_words(
            directory,
            percentage,
            rng
        )

    else:
        raise ValueError(
            f"Unknown perturbation type: "
            f"{perturbation_type}"
        )


# ============================================================
# INITIAL HIDING
# ============================================================

def perform_original_hiding():
    """
    Hiding is performed ONCE using the intact public directory.

    All original implementation functions remain unchanged.
    """

    print(
        "\n========== ORIGINAL HIDING =========="
    )

    reset_objects(
        ORIGINAL_DIRECTORY
    )

    patch_experimental_input(
        SECRET_MESSAGE,
        KEY_T,
        FIRST_THRESHOLD_S1
    )

    buffer = io.StringIO()

    with contextlib.redirect_stdout(buffer):

        result = (
            stegomain
            .application_hiding_for_direct_extraction()
        )

    if len(result) != 9:

        raise RuntimeError(
            "Unexpected hiding return format. "
            f"Expected 9 values, obtained {len(result)}."
        )

    (
        matrix_original,
        label_stego,
        secret_key,
        original_rank_tuples,
        first_threshold,
        sequence_number,
        stego_file,
        triplets,
        list_asciis
    ) = result

    print("Original hiding successful.")
    print("Stego-file       :", stego_file)
    print("Sequence number  :", sequence_number)
    print("Triplet          :", triplets)
    print(
        "ASCII coordinates:",
        len(list_asciis)
    )

    return {
        "matrix_original": matrix_original,
        "label_stego": label_stego,
        "secret_key": secret_key,
        "first_threshold": first_threshold,
        "sequence_number": sequence_number,
        "stego_file": stego_file,
        "triplets": triplets,
        "list_asciis": list_asciis,
    }


# ============================================================
# REBUILD RECEIVER STRUCTURES
# ============================================================

def rebuild_receiver_structures(
    perturbed_directory,
    secret_key
):
    """
    Rebuilds Word Rank Maps and Word Matrix from the
    perturbed public directory exactly as the receiver does.

    Existing Hiding/Extraction methods are reused unchanged.
    """

    reset_objects(
        perturbed_directory
    )

    results, sorted_total = (
        stegomain
        .new_hiding
        .list_words_by_occurrences()
    )

    list_tuple_index_word_occurence = []

    for index, (
        word,
        occurrence
    ) in enumerate(
        sorted_total,
        start=1
    ):

        list_tuple_index_word_occurence.append(
            (
                index,
                word,
                occurrence
            )
        )

    matrix = (
        stegomain
        .new_hiding
        .create_word_matrix_from_tuples(
            secret_key,
            list_tuple_index_word_occurence
        )
    )

    return (
        matrix,
        list_tuple_index_word_occurence
    )


# ============================================================
# RECOVER COMPLETE MESSAGE FROM EXISTING EXTRACTION OUTPUT
# ============================================================

def parse_extracted_message(log_text):
    """
    application_extraction_after_hiding() currently prints
    the complete message but returns only words_at_positions.

    We therefore read its existing printed output instead
    of modifying the extraction function.
    """

    marker = "The secret message is:"

    relevant_lines = [
        line.strip()
        for line in log_text.splitlines()
        if marker in line
    ]

    if not relevant_lines:
        return ""

    line = relevant_lines[-1]

    payload = line.split(
        marker,
        1
    )[1].strip()

    recovered_words = []

    # Find every printed Python list
    list_strings = re.findall(
        r"\[[^\[\]]*\]",
        payload
    )

    for list_string in list_strings:

        try:
            value = ast.literal_eval(
                list_string
            )

            if isinstance(value, list):

                for item in value:

                    recovered_words.extend(
                        normalize_words(item)
                    )

        except Exception:
            pass

    # Case where the first word is printed outside a list
    if list_strings:

        first_list_position = payload.find("[")

        prefix = payload[
            :first_list_position
        ].strip(" ,")

        if prefix:

            try:

                value = ast.literal_eval(
                    prefix
                )

                recovered_words = (
                    normalize_words(value)
                    + recovered_words
                )

            except Exception:

                recovered_words = (
                    normalize_words(prefix)
                    + recovered_words
                )

    # No Python list found
    elif not recovered_words:

        recovered_words = normalize_words(
            payload
        )

    return " ".join(
        recovered_words
    )


# ============================================================
# EXISTING EXTRACTION — UNCHANGED
# ============================================================

def run_existing_extraction(
    perturbed_directory,
    hiding_data
):
    """
    Calls the ORIGINAL
    application_extraction_after_hiding()
    without modifying it.
    """

    (
        perturbed_matrix,
        perturbed_rank_tuples
    ) = rebuild_receiver_structures(
        perturbed_directory,
        hiding_data["secret_key"]
    )

    buffer = io.StringIO()

    try:

        with contextlib.redirect_stdout(buffer):

            stegomain.application_extraction_after_hiding(
                perturbed_matrix,
                hiding_data["label_stego"],
                hiding_data["secret_key"],
                perturbed_rank_tuples,
                hiding_data["first_threshold"],
                hiding_data["sequence_number"],
                hiding_data["triplets"],
                hiding_data["list_asciis"]
            )

        log_text = buffer.getvalue()

        extracted_message = (
            parse_extracted_message(
                log_text
            )
        )

        expected = normalize_message(
            SECRET_MESSAGE
        )

        observed = normalize_message(
            extracted_message
        )

        correct = (
            observed == expected
        )

        return {
            "correct": correct,
            "extracted_message": observed,
            "error": "",
            "log": log_text,
        }

    except BaseException as error:

        return {
            "correct": False,
            "extracted_message": "",
            "error": str(error),
            "log": buffer.getvalue(),
        }


# ============================================================
# ONE ROBUSTNESS TRIAL
# ============================================================

def run_one_trial(
    hiding_data,
    perturbation_type,
    percentage,
    trial
):

    trial_directory = os.path.join(
        TEMP_ROOT,
        (
            f"{perturbation_type}_"
            f"{percentage:02d}_"
            f"trial_{trial:03d}"
        )
    )

    if os.path.exists(
        trial_directory
    ):
        shutil.rmtree(
            trial_directory
        )

    shutil.copytree(
        ORIGINAL_DIRECTORY,
        trial_directory
    )

    seed = (
        RANDOM_SEED
        + trial
        + percentage * 1000
        + PERTURBATION_TYPES.index(
            perturbation_type
        ) * 100000
    )

    original_word_count = (
        count_directory_words(
            trial_directory
        )
    )

    n_changes = perturb_directory(
        trial_directory,
        perturbation_type,
        percentage,
        seed
    )

    perturbed_word_count = (
        count_directory_words(
            trial_directory
        )
    )

    extraction_result = (
        run_existing_extraction(
            trial_directory,
            hiding_data
        )
    )

    return {
        "perturbation_type":
            perturbation_type,

        "perturbation_percent":
            percentage,

        "trial":
            trial,

        "original_word_count":
            original_word_count,

        "perturbed_word_count":
            perturbed_word_count,

        "number_of_changes":
            n_changes,

        "correct_extraction":
            extraction_result[
                "correct"
            ],

        "extracted_message":
            extraction_result[
                "extracted_message"
            ],

        "error":
            extraction_result[
                "error"
            ],
    }


# ============================================================
# COMPLETE CAMPAIGN
# ============================================================

def run_robustness_campaign():

    os.makedirs(
        OUTPUT_DIRECTORY,
        exist_ok=True
    )

    os.makedirs(
        TEMP_ROOT,
        exist_ok=True
    )

    # --------------------------------------------------------
    # Hide ONCE with intact directory
    # --------------------------------------------------------

    hiding_data = (
        perform_original_hiding()
    )

    rows = []

    # --------------------------------------------------------
    # Perturbation experiments
    # --------------------------------------------------------

    for perturbation_type in (
        PERTURBATION_TYPES
    ):

        for percentage in (
            PERTURBATION_LEVELS
        ):

            print(
                "\n"
                f"{perturbation_type.upper()} "
                f"- {percentage}%"
            )

            for trial in range(
                1,
                N_TRIALS + 1
            ):

                row = run_one_trial(
                    hiding_data,
                    perturbation_type,
                    percentage,
                    trial
                )

                rows.append(row)

                status = (
                    "SUCCESS"
                    if row[
                        "correct_extraction"
                    ]
                    else "FAILURE"
                )

                print(
                    f"Trial {trial:02d}: "
                    f"{status}"
                )

    # --------------------------------------------------------
    # Save detailed results
    # --------------------------------------------------------

    fieldnames = [
        "perturbation_type",
        "perturbation_percent",
        "trial",
        "original_word_count",
        "perturbed_word_count",
        "number_of_changes",
        "correct_extraction",
        "extracted_message",
        "error",
    ]

    with open(
        DETAIL_RESULTS_FILE,
        "w",
        encoding="utf-8",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames
        )

        writer.writeheader()

        writer.writerows(
            rows
        )

    # --------------------------------------------------------
    # Compute summary
    # --------------------------------------------------------

    summary = []

    for perturbation_type in (
        PERTURBATION_TYPES
    ):

        for percentage in (
            PERTURBATION_LEVELS
        ):

            subset = [
                row
                for row in rows
                if (
                    row[
                        "perturbation_type"
                    ]
                    == perturbation_type
                    and
                    row[
                        "perturbation_percent"
                    ]
                    == percentage
                )
            ]

            successes = sum(
                1
                for row in subset
                if row[
                    "correct_extraction"
                ]
            )

            total = len(
                subset
            )

            correct_extraction_rate = (
                100.0
                * successes
                / total
                if total
                else 0.0
            )

            summary.append({
                "perturbation_type":
                    perturbation_type,

                "perturbation_percent":
                    percentage,

                "successful_extractions":
                    successes,

                "trials":
                    total,

                "correct_extraction_rate":
                    correct_extraction_rate,
            })

    # --------------------------------------------------------
    # Save summary
    # --------------------------------------------------------

    summary_fields = [
        "perturbation_type",
        "perturbation_percent",
        "successful_extractions",
        "trials",
        "correct_extraction_rate",
    ]

    with open(
        SUMMARY_RESULTS_FILE,
        "w",
        encoding="utf-8",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=summary_fields
        )

        writer.writeheader()

        writer.writerows(
            summary
        )

    # --------------------------------------------------------
    # Plot
    # --------------------------------------------------------

    plt.figure(
        figsize=(8, 5)
    )

    for perturbation_type in (
        PERTURBATION_TYPES
    ):

        subset = [
            row
            for row in summary
            if row[
                "perturbation_type"
            ]
            == perturbation_type
        ]

        x = [
            row[
                "perturbation_percent"
            ]
            for row in subset
        ]

        y = [
            row[
                "correct_extraction_rate"
            ]
            for row in subset
        ]

        plt.plot(
            x,
            y,
            marker="o",
            linewidth=2,
            label=perturbation_type.capitalize()
        )

    plt.xlabel(
        "Public-directory perturbation (%)"
    )

    plt.ylabel(
        "Correct extraction rate (%)"
    )

    plt.xticks(
        PERTURBATION_LEVELS
    )

    plt.ylim(
        -5,
        105
    )

    plt.grid(
        True,
        linestyle="--",
        alpha=0.4
    )

    plt.legend()

    plt.tight_layout()

    plt.savefig(
        FIGURE_PDF,
        bbox_inches="tight"
    )

    plt.savefig(
        FIGURE_PNG,
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    # --------------------------------------------------------
    # Print final summary
    # --------------------------------------------------------

    print(
        "\n"
        "======================================"
    )
    print(
        "ROBUSTNESS EXPERIMENT SUMMARY"
    )
    print(
        "======================================"
    )

    for row in summary:

        print(
            f"{row['perturbation_type']:12s} "
            f"{row['perturbation_percent']:>3}% : "
            f"{row['correct_extraction_rate']:6.2f}% "
            f"({row['successful_extractions']}/"
            f"{row['trials']})"
        )

    print(
        "\nGenerated files:"
    )
    print(
        DETAIL_RESULTS_FILE
    )
    print(
        SUMMARY_RESULTS_FILE
    )
    print(
        FIGURE_PDF
    )
    print(
        FIGURE_PNG
    )

    return rows, summary


# ============================================================
# RUN
# ============================================================

if __name__ == "__main__":

    run_robustness_campaign()