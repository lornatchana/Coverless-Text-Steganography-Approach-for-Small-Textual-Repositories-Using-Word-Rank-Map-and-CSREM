import os
import re
import io
import csv
import shutil
import random
import tempfile
import contextlib
import uuid
from collections import Counter, defaultdict

import matplotlib.pyplot as plt

import main as stegomain
from hiding1 import Hiding
from extraction import Extraction
from ascii import Ascii_transform

new_ascii = Ascii_transform(situation="ok")


# ============================================================
# CONFIGURATION
# ============================================================

ORIGINAL_DIRECTORY = os.path.abspath("public directory1")
SECRET_MESSAGE = "please tell me who is john to you"
KEY_T = 10
FIRST_THRESHOLD_S1 = 2

PERTURBATION_LEVELS = [0, 1, 5, 10, 20, 50, 100]  # percentages
PERTURBATION_TYPES = ["deletion", "addition", "replacement"]
N_TRIALS = 50
NAME_MODES = ["preserved", "renamed"]
RANDOM_SEED = 20261205

OUTPUT_DIR = "robustness_stego_joint_outputs"
RESULTS_CSV = os.path.join(OUTPUT_DIR, "robustness_stego_joint_results.csv")
SUMMARY_CSV = os.path.join(OUTPUT_DIR, "robustness_stego_joint_summary.csv")
FIGURE_PDF = os.path.join(OUTPUT_DIR, "robustness_stego_joint_perturbation.pdf")
FIGURE_PNG = os.path.join(OUTPUT_DIR, "robustness_stego_joint_perturbation.png")


# ============================================================
# BASIC HELPERS
# ============================================================

def normalize_words(text):
    return re.findall(r"\b\w+\b", text.lower())


def patch_user_inputs(hiding_obj, secret_message, key, first_threshold):
    secret_words = normalize_words(secret_message)

    def patched_get_secret_and_threshold(number_of_word):
        if key * key > number_of_word:
            raise ValueError(
                f"T={key} requires at least {key * key} ranked words, "
                f"but the directory contains only {number_of_word}."
            )
        return key, first_threshold, secret_words.copy()

    hiding_obj.get_secret_and_threshold = patched_get_secret_and_threshold


def configure_main_directory(directory, secret_message=None, key=None, first_threshold=None):
    """Redirect the original implementation to a specific directory."""
    stegomain.directory = directory
    stegomain.new_hiding = Hiding(directory, label_stego={})
    stegomain.new_extraction = Extraction(directory, label_stego={})

    if secret_message is not None:
        patch_user_inputs(
            stegomain.new_hiding,
            secret_message,
            key,
            first_threshold,
        )


def read_text_file(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        with open(path, "r", encoding="ISO-8859-1") as f:
            return f.read()


def write_text_file(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def list_txt_files(directory):
    return sorted(
        os.path.join(directory, name)
        for name in os.listdir(directory)
        if name.lower().endswith(".txt")
        and os.path.isfile(os.path.join(directory, name))
    )


def build_global_vocabulary(directory):
    vocab = []
    for path in list_txt_files(directory):
        vocab.extend(normalize_words(read_text_file(path)))
    return sorted(set(vocab))


# ============================================================
# STEP 1 — HIDE ONCE IN THE INTACT DIRECTORY
# ============================================================

def run_reference_hiding():
    configure_main_directory(
        ORIGINAL_DIRECTORY,
        SECRET_MESSAGE,
        KEY_T,
        FIRST_THRESHOLD_S1,
    )

    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        # Isolate any automatic exports produced by main.py.
        previous_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="robustness_reference_") as work:
            # Preserve relative RSA key paths without touching existing outputs.
            private_source = os.path.join(previous_cwd, "private directory")
            if os.path.isdir(private_source):
                shutil.copytree(private_source, os.path.join(work, "private directory"))
            try:
                os.chdir(work)
                result = stegomain.application_hiding_for_direct_extraction()
            finally:
                os.chdir(previous_cwd)

    if len(result) == 9:
        (
            matrix1,
            label_stego,
            secret_key,
            list_tuple_index_word_occurrence,
            first_threshold,
            sequence_number,
            stego_file,
            triplet,
            relative_codes,
        ) = result
    elif len(result) == 8:
        (
            matrix1,
            label_stego,
            secret_key,
            list_tuple_index_word_occurrence,
            first_threshold,
            sequence_number,
            triplet,
            relative_codes,
        ) = result
        stego_file = None
    else:
        raise ValueError(f"Unexpected hiding return length: {len(result)}")

    if stego_file is None:
        raise ValueError(
            "The current main.py did not return the selected stego-file. "
            "Use the version that returns third_element."
        )

    return {
        "matrix": matrix1,
        "T": secret_key,
        "S1": first_threshold,
        "r": sequence_number,
        "stego_file": os.path.basename(str(stego_file)),
        "triplet": triplet,
        "relative_codes": relative_codes,
        "original_message_words": normalize_words(SECRET_MESSAGE),
        "raw_log": buffer.getvalue(),
    }


# ============================================================
# STEP 2 — PERTURB ONLY THE RECEIVED STEGO-FILE
# ============================================================

def perturb_tokens(tokens, perturbation_type, percentage, vocabulary, rng):
    if percentage == 0 or not tokens:
        return tokens.copy()

    n_changes = max(1, round(len(tokens) * percentage / 100.0))
    n_changes = min(n_changes, len(tokens))

    if perturbation_type == "deletion":
        remove_positions = set(rng.sample(range(len(tokens)), n_changes))
        return [tok for i, tok in enumerate(tokens) if i not in remove_positions]

    if perturbation_type == "replacement":
        out = tokens.copy()
        positions = rng.sample(range(len(out)), n_changes)
        for pos in positions:
            current = out[pos]
            candidates = [w for w in vocabulary if w != current]
            if candidates:
                out[pos] = rng.choice(candidates)
        return out

    if perturbation_type == "addition":
        out = tokens.copy()
        # Insert words drawn from the existing corpus vocabulary. This changes
        # frequencies/ranks without introducing an artificial out-of-domain vocabulary.
        for _ in range(n_changes):
            word = rng.choice(vocabulary)
            pos = rng.randint(0, len(out))
            out.insert(pos, word)
        return out

    raise ValueError(f"Unknown perturbation type: {perturbation_type}")


def create_received_stego_file(reference, perturbation_type, percentage, seed, vocabulary, temp_dir):
    """Create a separate received copy; never change the shared repository."""
    original = os.path.join(ORIGINAL_DIRECTORY, reference["stego_file"])
    received = os.path.join(temp_dir, reference["stego_file"])
    if percentage == 0:
        shutil.copyfile(original, received)
    else:
        tokens = normalize_words(read_text_file(original))
        modified = perturb_tokens(
            tokens, perturbation_type, percentage, vocabulary, random.Random(seed)
        )
        write_text_file(received, " ".join(modified))
    return received


def recover_original_stego_file(received_path):
    """The transmitted filename is preserved by the content-only attack."""
    identity = os.path.basename(received_path)
    original = os.path.join(ORIGINAL_DIRECTORY, identity)
    if not os.path.isfile(original):
        raise FileNotFoundError(f"Original stego-file unavailable: {identity}")
    return original


# ============================================================
# STEP 3 — REBUILD RECEIVER CONTEXT FROM THE UNCHANGED PUBLIC DIRECTORY
# ============================================================

def enumerate_receiver_contexts(directory, T, S1, r, stego_file=None):
    hiding = Hiding(directory, label_stego={})

    results, sorted_total = hiding.list_words_by_occurrences()

    if len(sorted_total) < T * T:
        raise ValueError(
            f"Public directory contains only {len(sorted_total)} distinct words; "
            f"at least {T*T} are required for T={T}."
        )

    # Local Word Rank Maps
    word_rank_map_t = {}
    for filename, words in results.items():
        for rank, (word, occurrence) in enumerate(words, start=1):
            word_rank_map_t.setdefault(word, []).append(
                (rank, occurrence, filename)
            )

    # Global Word Rank Map
    list_tuple_index_word_occurrence = []
    for rank, (word, occurrence) in enumerate(sorted_total, start=1):
        list_tuple_index_word_occurrence.append((rank, word, occurrence))

    # The first T global words are used for stego-object selection in the
    # current implementation.
    t_first_word_dict = {}
    t_words = []
    for rank, (word, occurrence) in enumerate(sorted_total[:T], start=1):
        t_first_word_dict[rank] = (word, occurrence)
        t_words.append(word)

    final_word_rank_map = {}
    for word in t_words:
        if word in word_rank_map_t:
            final_word_rank_map[word] = [word_rank_map_t[word]]

    conversion_bit = hiding.convert_to_bits(final_word_rank_map, S1)
    count_0, count_1 = hiding.bit_comparison(conversion_bit)

    groups_from_0 = stegomain.build_ranked_groups(count_0, min_bits=2)
    groups_from_1 = stegomain.build_ranked_groups(count_1, min_bits=2)
    candidate_groups = groups_from_0 + groups_from_1

    matrix = hiding.create_word_matrix_from_tuples(T, list_tuple_index_word_occurrence)
    seen = set()
    for group in candidate_groups:
        label = hiding.create_label_stego(group, t_first_word_dict)
        possibilities = hiding.objet_stego_possible(label, final_word_rank_map)
        _, choices = hiding.objet_stego_choice(possibilities)
        for (word, (global_rank, new_rank)), tuples in choices.items():
            if global_rank != r:
                continue
            files = sorted({os.path.basename(str(t[2])) for t in tuples
                            if t and len(t) >= 3 and t[0] != 0})
            if stego_file is not None:
                files = [f for f in files if f == os.path.basename(stego_file)]
            for filename in files:
                key = (filename, new_rank)
                if key in seen:
                    continue
                seen.add(key)
                yield {
                    "candidate_file": filename,
                    "label_stego": label.copy(),
                    "second_threshold": new_rank,
                    "list_tuple_index_word_occurrence": list_tuple_index_word_occurrence,
                    "matrix": matrix,
                }


def rebuild_receiver_context(directory, T, S1, r, stego_file):
    return next(enumerate_receiver_contexts(directory, T, S1, r, stego_file))


def receiver_search(received_path, receiver_data, name_preserved):
    # No original filename or secret message is passed to this function.
    # With a renamed file, ignore its name and content entirely.
    known_name = os.path.basename(received_path) if name_preserved else None
    messages = {}
    candidate_files = set()
    tested = 0
    for context in enumerate_receiver_contexts(
        ORIGINAL_DIRECTORY, receiver_data["T"], receiver_data["S1"],
        receiver_data["r"], known_name
    ):
        tested += 1
        candidate_files.add(context["candidate_file"])
        try:
            words = tuple(extract_from_recovered_stego_file(receiver_data, context))
        except (ValueError, IndexError, TypeError, KeyError):
            continue
        if words:
            messages.setdefault(words, set()).add(context["candidate_file"])
    # Never select the answer by comparing candidates with the secret message.
    if len(messages) != 1:
        return [], tested, len(messages), "", len(candidate_files)
    words, files = next(iter(messages.items()))
    return list(words), tested, 1, ";".join(sorted(files)), len(candidate_files)


# ============================================================
# STEP 4 — EXTRACT USING ORIGINAL RECONSTRUCTION INFORMATION
# ============================================================

def extract_from_recovered_stego_file(reference, context):
    extraction = Extraction(ORIGINAL_DIRECTORY, context["label_stego"])

    bit_matrix = extraction.create_bit_matrix_from_tuples_extraction_step(
        reference["T"],
        context["list_tuple_index_word_occurrence"],
        context["second_threshold"],
    )

    # The corrected Algorithm 6: recover (i1, j1) from the CSREM triplet.
    reference_position = extraction.recover_reference_position_from_csre_triplet(
        bit_matrix,
        reference["triplet"],
    )

    _, first_words = extraction.create_table_and_get_words(
        reference["T"],
        context["list_tuple_index_word_occurrence"],
        [reference_position],
    )

    if not first_words:
        raise ValueError("The first secret word could not be recovered.")

    first_word = first_words[0]
    recovered_words = [first_word]

    for encoded_coordinate in reference["relative_codes"]:
        recovered = new_ascii.application_ascii(
            encoded_coordinate,
            [first_word],
            context["matrix"],
            reference_position,
            keyword="extraction",
        )

        if isinstance(recovered, (list, tuple)):
            recovered_words.extend(str(w).lower() for w in recovered)
        else:
            recovered_words.append(str(recovered).lower())

    return normalize_words(" ".join(recovered_words))


# ============================================================
# STEP 5 — CAMPAIGN
# ============================================================

def run_campaign():
    # Each run gets its own output folder; earlier results are never overwritten.
    global RESULTS_CSV, SUMMARY_CSV, FIGURE_PDF, FIGURE_PNG
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    run_dir = tempfile.mkdtemp(prefix="stego_file_run_", dir=OUTPUT_DIR)
    RESULTS_CSV = os.path.join(run_dir, os.path.basename(RESULTS_CSV))
    SUMMARY_CSV = os.path.join(run_dir, os.path.basename(SUMMARY_CSV))
    FIGURE_PDF = os.path.join(run_dir, os.path.basename(FIGURE_PDF))
    FIGURE_PNG = os.path.join(run_dir, os.path.basename(FIGURE_PNG))

    print("Hiding the reference message once in the intact directory...")
    reference = run_reference_hiding()

    print("Reference hiding completed")
    print("  r          =", reference["r"])
    print("  stego-file =", reference["stego_file"])
    print("  triplet    =", reference["triplet"])
    print("  message    =", " ".join(reference["original_message_words"]))

    vocabulary = build_global_vocabulary(ORIGINAL_DIRECTORY)
    context = rebuild_receiver_context(
        ORIGINAL_DIRECTORY, reference["T"], reference["S1"],
        reference["r"], reference["stego_file"],
    )
    original_path = os.path.join(ORIGINAL_DIRECTORY, reference["stego_file"])
    with contextlib.redirect_stdout(io.StringIO()):
        baseline = extract_from_recovered_stego_file(reference, context)
    if baseline != reference["original_message_words"]:
        raise RuntimeError("Unmodified baseline failed: aborting robustness campaign.")
    n_words = len(normalize_words(read_text_file(original_path)))
    print("Original stego-file word count:", n_words)
    rows = []

    receiver_data = {k: reference[k] for k in ("T", "S1", "r", "triplet", "relative_codes")}
    for name_mode in NAME_MODES:
        for perturbation_type in PERTURBATION_TYPES:
            for level in PERTURBATION_LEVELS:
                for trial in range(1, N_TRIALS + 1):
                    seed = RANDOM_SEED + 100000 * PERTURBATION_TYPES.index(perturbation_type) + 1000 * level + trial
                    recovered_words, error = [], ""
                    tested = distinct_messages = candidate_files = 0
                    identities = ""
                    received_words = None
                    received_name = ""
                    try:
                        with tempfile.TemporaryDirectory(prefix="received_stego_") as work:
                            received = create_received_stego_file(reference, perturbation_type, level, seed, vocabulary, work)
                            if name_mode == "renamed":
                                attacked_name = "altered_" + uuid.UUID(int=random.Random(seed).getrandbits(128)).hex + ".txt"
                                while os.path.exists(os.path.join(ORIGINAL_DIRECTORY, attacked_name)):
                                    attacked_name = "altered_" + uuid.uuid4().hex + ".txt"
                                renamed = os.path.join(work, attacked_name)
                                os.rename(received, renamed)
                                received = renamed
                            received_name = os.path.basename(received)
                            received_words = len(normalize_words(read_text_file(received)))
                            with contextlib.redirect_stdout(io.StringIO()):
                                recovered_words, tested, distinct_messages, identities, candidate_files = receiver_search(
                                    received, receiver_data, name_mode == "preserved"
                                )
                            if distinct_messages == 0:
                                error = "No valid reconstruction"
                            elif distinct_messages > 1:
                                error = "Ambiguous reconstruction"
                            elif recovered_words != reference["original_message_words"]:
                                error = "Incorrect reconstructed message"
                    except Exception as exc:
                        error = f"{type(exc).__name__}: {exc}"
                    success = not error and recovered_words == reference["original_message_words"]
                    rows.append({
                        "name_mode": name_mode, "perturbation_type": perturbation_type,
                        "perturbation_percent": level, "trial": trial,
                        "original_stego_words": n_words, "received_stego_words": received_words,
                        "received_filename": received_name,
                        "candidate_contexts": tested, "candidate_files": candidate_files,
                        "distinct_candidate_messages": distinct_messages,
                        "compatible_filenames": identities, "success": int(success),
                        "original_message": " ".join(reference["original_message_words"]),
                        "recovered_message": " ".join(recovered_words),
                        "r": reference["r"], "stego_file": reference["stego_file"],
                        "triplet": str(reference["triplet"]), "error": error,
                    })
                    print(f"{name_mode:9s} | {perturbation_type:11s} | {level:3}% | {trial:2}/{N_TRIALS} | {'SUCCESS' if success else 'FAIL'}")

    save_detailed_results(rows)
    summary = summarize_results(rows)
    save_summary(summary)
    plot_results(summary)

    print("\nGenerated:")
    print(" ", RESULTS_CSV)
    print(" ", SUMMARY_CSV)
    print(" ", FIGURE_PDF)
    print(" ", FIGURE_PNG)

    return rows, summary


# ============================================================
# RESULTS
# ============================================================

def save_detailed_results(rows):
    fieldnames = ["name_mode", "perturbation_type", "perturbation_percent", "trial",
                  "original_stego_words", "received_stego_words", "received_filename",
                  "candidate_contexts", "candidate_files", "distinct_candidate_messages",
                  "compatible_filenames", "success", "original_message", "recovered_message",
                  "r", "stego_file", "triplet", "error"]

    with open(RESULTS_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def summarize_results(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[(row["name_mode"], row["perturbation_type"], row["perturbation_percent"])].append(row)
    summary = []
    for (mode, attack, level), values in grouped.items():
        correct = sum(v["success"] for v in values)
        total = len(values)
        summary.append({
            "name_mode": mode, "perturbation_type": attack, "perturbation_percent": level,
            "correct_extractions": correct, "trials": total,
            "correct_extraction_rate_percent": 100.0 * correct / total,
            "ambiguous_trials": sum(v["distinct_candidate_messages"] > 1 for v in values),
        })
    return summary


def save_summary(summary):
    with open(SUMMARY_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)


def plot_results(summary):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharey=True)
    x = list(range(len(PERTURBATION_LEVELS)))
    for ax, mode in zip(axes, NAME_MODES):
        for attack, marker, linestyle in zip(PERTURBATION_TYPES, ["o", "s", "^"], ["-", "--", ":"]):
            subset = sorted((r for r in summary if r["name_mode"] == mode and r["perturbation_type"] == attack),
                            key=lambda r: r["perturbation_percent"])
            ax.plot(x, [r["correct_extraction_rate_percent"] for r in subset],
                    marker=marker, linestyle=linestyle, label=attack.capitalize(), fillstyle="none")
        ax.set_title("Filename preserved" if mode == "preserved" else "Filename altered")
        ax.set_xlabel("Content perturbation (%)")
        ax.set_xticks(x, [str(v) for v in PERTURBATION_LEVELS])
        ax.set_ylim(-2, 105)
        ax.grid(True, linestyle="--", alpha=.4)
        ax.legend()
    axes[0].set_ylabel("Correct extraction rate (%)")
    fig.tight_layout()
    fig.savefig(FIGURE_PDF, bbox_inches="tight")
    fig.savefig(FIGURE_PNG, dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    run_campaign()
