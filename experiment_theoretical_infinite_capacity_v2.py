import os
import csv
import io
import contextlib
import importlib
import traceback

import matplotlib.pyplot as plt

import main as stegomain


LABEL_STEGO_DEFAULT = {
    (3, 1): "you",
    (4, 2): "see",
    (5, 3): "of",
}


def read_messages(path="messages_secret.txt"):
    with open(path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f.readlines() if line.strip()]


def count_words(text):
    return len(text.split())


def compute_auxiliary_data_size(message_text, triplets, list_asciis):
    """
    Même logique que ton code :
    - Secret bits = taille UTF-8 du message en bits
    - Triplet size = len(triplets)
    - ASCII coordinate size = somme des len(ascii_string.split())
    - ADS = Triplet size + ASCII coordinate size
    """

    secret_bits = len(message_text.encode("utf-8")) * 8

    triplet_size = len(triplets) if triplets is not None else 0

    ascii_coordinate_size = 0
    if list_asciis:
        for ascii_string in list_asciis:
            if ascii_string:
                ascii_coordinate_size += len(ascii_string.split())

    ads = triplet_size + ascii_coordinate_size

    return {
        "secret_bits": secret_bits,
        "triplet_size": triplet_size,
        "ascii_coordinate_size": ascii_coordinate_size,
        "ADS": ads,
    }


def reset_stego_objects(directory):
    """
    Réinitialise les objets globaux du main avec le public directory voulu.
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

    stegomain.new_ascii = stegomain.Ascii_transform(situation="ok")

def resolve_stego_file_path(directory, stego_file):
    if stego_file is None:
        raise FileNotFoundError("stego_file is None.")

    stego_file = str(stego_file).strip()

    possible_paths = [
        stego_file,
        os.path.join(directory, stego_file),
        os.path.abspath(stego_file),
        os.path.abspath(os.path.join(directory, stego_file)),
    ]

    for path in possible_paths:
        if os.path.isfile(path):
            return path

    raise FileNotFoundError(
        f"Unable to locate stego-file '{stego_file}'. Tried: {possible_paths}"
    )


def count_words_in_file(file_path):
    """
    Compte le nombre de mots dans le stego-file sélectionné.
    """
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return len(f.read().split())


def get_crypto_file_sizes():
    """Mesure la taille réelle des données de reconstruction avant/après chiffrement."""
    plain_path = getattr(stegomain, "PLAIN_RECONSTRUCTION_FILE",
                         os.path.join("private directory", "reconstruction.json"))
    encrypted_path = getattr(stegomain, "ENCRYPTED_RECONSTRUCTION_FILE",
                             os.path.join("private directory", "reconstruction.enc.json"))

    plain_size = os.path.getsize(plain_path) if os.path.isfile(plain_path) else None
    encrypted_size = os.path.getsize(encrypted_path) if os.path.isfile(encrypted_path) else None
    overhead = None
    ratio = None
    if plain_size is not None and encrypted_size is not None:
        overhead = encrypted_size - plain_size
        ratio = encrypted_size / plain_size if plain_size > 0 else None

    return {
        "plain_reconstruction_size_bytes": plain_size,
        "encrypted_reconstruction_size_bytes": encrypted_size,
        "encryption_overhead_bytes": overhead,
        "encryption_expansion_ratio": ratio,
    }

def run_hiding_once(secret_message, key, first_threshold, directory):
    """
    Lance une dissimulation avec :
    - un message secret donné
    - une key T donnée
    - un first threshold S1 donné
    - un public directory donné

    Retourne les métriques utiles pour les tableaux.
    """

    reset_stego_objects(directory)
    patch_user_inputs(secret_message, key, first_threshold)

    metrics = {
        "message_length_words": count_words(secret_message),
        "message": secret_message,
        "key_T": key,
        "first_threshold_S1": first_threshold,
        "secret_bits": len(secret_message.encode("utf-8")) * 8,
        "triplet_size": "",
        "ascii_coordinate_size": "",
        "ADS": "",
        "stego_file": "",
        "n_words_cover": "",
        "effective_ER": "",
        "effective_ER_logical": "",
        "plain_reconstruction_size_bytes": "",
        "encrypted_reconstruction_size_bytes": "",
        "encryption_overhead_bytes": "",
        "encryption_expansion_ratio": "",
        "stego_file_size_bytes": "",
        "sequence_number_size_bytes": "",
        "secure_payload_efficiency": "",
        "candidate_groups": 0,
        "attempted_groups": 0,
        "possible_stego_objects_total": 0,
        "possible_stego_objects_max": 0,
        "sequence_number": "",
        "triplets": "",
        "list_asciis": "",
        "success": False,
        "error": "",
        "raw_log": "",
    }

    # Vérification de couverture avec la vraie Word Matrix
    coverage = check_message_coverage(secret_message, key)

    if not coverage["covered"]:
        metrics["error"] = (
            f"Message not covered by Word Matrix for T={key}. "
            f"Missing words: {coverage['missing_words']}"
        )
        return metrics

    # Après check_message_coverage(), on repatche par sécurité
    patch_user_inputs(secret_message, key, first_threshold)

    original_build_ranked_groups = stegomain.build_ranked_groups

    def wrapped_build_ranked_groups(count_dict, min_bits=2):
        groups = original_build_ranked_groups(count_dict, min_bits=min_bits)
        metrics["candidate_groups"] += len(groups)
        return groups

    stegomain.build_ranked_groups = wrapped_build_ranked_groups

    original_objet_stego_choice = stegomain.new_hiding.objet_stego_choice

    def wrapped_objet_stego_choice(objet_stego_possibilities):
        final_objet_stego, final_objet_stego_choice_candidate = original_objet_stego_choice(
            objet_stego_possibilities
        )

        possible_count = 0

        if isinstance(final_objet_stego_choice_candidate, dict):
            for key_candidate, values in final_objet_stego_choice_candidate.items():
                if values:
                    for tpl in values:
                        try:
                            if tpl and tpl[0] != 0:
                                possible_count += 1
                        except Exception:
                            pass

        metrics["possible_stego_objects_total"] += possible_count
        metrics["possible_stego_objects_max"] = max(
            metrics["possible_stego_objects_max"],
            possible_count
        )

        return final_objet_stego, final_objet_stego_choice_candidate

    stegomain.new_hiding.objet_stego_choice = wrapped_objet_stego_choice

    buffer = io.StringIO()

    try:
        with contextlib.redirect_stdout(buffer):
            result = stegomain.application_hiding_for_direct_extraction()

        raw_log = buffer.getvalue()
        metrics["raw_log"] = raw_log
        metrics["attempted_groups"] = raw_log.count("[Attempt #")

        if len(result) == 9:
            (
                matrix1,
                label_stego,
                secret_key,
                list_tuple_index_word_occurence,
                returned_first_threshold,
                second_element,
                third_element,
                triplets,
                list_asciis
            ) = result

        elif len(result) == 8:
            (
                matrix1,
                label_stego,
                secret_key,
                list_tuple_index_word_occurence,
                returned_first_threshold,
                second_element,
                triplets,
                list_asciis
            ) = result

            third_element = None

        else:
            raise ValueError(
                f"Unexpected number of returned values from application_hiding_for_direct_extraction(): {len(result)}"
            )

        metrics["success"] = True

        ads_info = compute_auxiliary_data_size(
            message_text=secret_message,
            triplets=triplets,
            list_asciis=list_asciis
        )

        metrics.update(ads_info)

        metrics["sequence_number"] = second_element
        metrics["stego_file"] = third_element
        metrics["triplets"] = str(triplets)
        metrics["list_asciis"] = str(list_asciis)

        try:
            stego_file_path = resolve_stego_file_path(directory, third_element)
            n_words_cover = count_words_in_file(stego_file_path)

            secret_bits = ads_info["secret_bits"]
            ads = ads_info["ADS"]

            # ER logique historique, conservé pour la comparaison avec les expériences antérieures.
            effective_er_logical = secret_bits / (n_words_cover + ads + 1)
            metrics["n_words_cover"] = n_words_cover
            metrics["effective_ER_logical"] = effective_er_logical
            metrics["effective_ER"] = effective_er_logical  # alias rétrocompatible

            # Taille réelle des fichiers de reconstruction.
            crypto_sizes = get_crypto_file_sizes()
            for name, value in crypto_sizes.items():
                metrics[name] = "" if value is None else value

            stego_file_size_bytes = os.path.getsize(stego_file_path)
            sequence_number_size_bytes = len(str(second_element).encode("utf-8"))
            metrics["stego_file_size_bytes"] = stego_file_size_bytes
            metrics["sequence_number_size_bytes"] = sequence_number_size_bytes

            encrypted_size = crypto_sizes["encrypted_reconstruction_size_bytes"]
            if encrypted_size is not None:
                total_transmitted_bits = 8 * (
                    stego_file_size_bytes
                    + sequence_number_size_bytes
                    + encrypted_size
                )
                metrics["secure_payload_efficiency"] = (
                    secret_bits / total_transmitted_bits if total_transmitted_bits > 0 else ""
                )

        except Exception as post_error:
            metrics["n_words_cover"] = ""
            metrics["effective_ER"] = ""
            metrics["effective_ER_logical"] = ""
            metrics["error"] = f"Hiding succeeded, but ER/crypto post-processing failed: {post_error}"

    except SystemExit as e:
        raw_log = buffer.getvalue()
        metrics["raw_log"] = raw_log
        metrics["attempted_groups"] = raw_log.count("[Attempt #")
        metrics["success"] = False
        metrics["error"] = extract_failure_reason(raw_log, default=f"SystemExit: {e}")

    except Exception as e:
        raw_log = buffer.getvalue()
        metrics["raw_log"] = raw_log
        metrics["attempted_groups"] = raw_log.count("[Attempt #")
        metrics["success"] = False
        metrics["error"] = extract_failure_reason(raw_log, default=str(e))
        metrics["traceback"] = traceback.format_exc()

    finally:
        stegomain.build_ranked_groups = original_build_ranked_groups

    return metrics


def check_message_coverage(secret_message, key):
    """
    Vérifie si tous les mots du message secret sont présents
    dans la Word Matrix réellement construite avec la key T.

    Important :
    - Ne fait PAS reset_stego_objects().
    - Ne modifie PAS new_hiding.
    - Vérifie la matrice réelle, pas seulement sorted_total[:T].
    """

    results, sorted_total = stegomain.new_hiding.list_words_by_occurrences()

    list_tuple_index_word_occurence = []
    for index, (word, occurrence) in enumerate(sorted_total, start=1):
        list_tuple_index_word_occurence.append((index, word, occurrence))

    matrix = stegomain.new_hiding.create_word_matrix_from_tuples(
        key,
        list_tuple_index_word_occurence
    )

    matrix_words = set()
    for row in matrix:
        for word in row:
            if word is not None:
                matrix_words.add(str(word).lower())

    secret_words = normalize_secret_message(secret_message)

    missing_words = [
        word for word in secret_words
        if word not in matrix_words
    ]

    return {
        "covered": len(missing_words) == 0,
        "missing_words": missing_words,
        "matrix_words": matrix_words,
    }
def extract_failure_reason(raw_log, default="Unknown error"):
    """
    Analyse les derniers messages affichés par le main pour comprendre pourquoi
    la dissimulation a échoué.
    """

    if not raw_log:
        return default

    lines = [line.strip() for line in raw_log.splitlines() if line.strip()]

    if not lines:
        return default

    important_keywords = [
        "No candidate group",
        "No valid stego-file candidate",
        "There's no valid objet-stego",
        "The word is not a part",
        "not found",
        "Program interruption",
        "Exiting the program",
    ]

    for line in reversed(lines):
        for keyword in important_keywords:
            if keyword in line:
                return line

    return lines[-1]


def save_auxiliary_results(rows, output_path="auxiliary_data_results.txt"):
    fieldnames = [
        "message_length_words",
        "message",
        "key_T",
        "first_threshold_S1",
        "stego_file",
        "n_words_cover",
        "secret_bits",
        "triplet_size",
        "ascii_coordinate_size",
        "ADS",
        "effective_ER",
        "effective_ER_logical",
        "plain_reconstruction_size_bytes",
        "encrypted_reconstruction_size_bytes",
        "encryption_overhead_bytes",
        "encryption_expansion_ratio",
        "stego_file_size_bytes",
        "sequence_number_size_bytes",
        "secure_payload_efficiency",
        "success",
        "error",
    ]

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()

        for row in rows:
            writer.writerow({
                "message_length_words": row.get("message_length_words", ""),
                "message": row.get("message", ""),
                "key_T": row.get("key_T", ""),
                "first_threshold_S1": row.get("first_threshold_S1", ""),
                "stego_file": row.get("stego_file", ""),
                "n_words_cover": row.get("n_words_cover", ""),
                "secret_bits": row.get("secret_bits", ""),
                "triplet_size": row.get("triplet_size", ""),
                "ascii_coordinate_size": row.get("ascii_coordinate_size", ""),
                "ADS": row.get("ADS", ""),
                "effective_ER": row.get("effective_ER", ""),
                "effective_ER_logical": row.get("effective_ER_logical", ""),
                "plain_reconstruction_size_bytes": row.get("plain_reconstruction_size_bytes", ""),
                "encrypted_reconstruction_size_bytes": row.get("encrypted_reconstruction_size_bytes", ""),
                "encryption_overhead_bytes": row.get("encryption_overhead_bytes", ""),
                "encryption_expansion_ratio": row.get("encryption_expansion_ratio", ""),
                "stego_file_size_bytes": row.get("stego_file_size_bytes", ""),
                "sequence_number_size_bytes": row.get("sequence_number_size_bytes", ""),
                "secure_payload_efficiency": row.get("secure_payload_efficiency", ""),
                "success": row.get("success", ""),
                "error": row.get("error", ""),
            })

def save_debug_logs(rows, folder="debug_logs"):
    os.makedirs(folder, exist_ok=True)

    for i, row in enumerate(rows, start=1):
        path = os.path.join(folder, f"ads_message_{i}_debug.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("MESSAGE:\n")
            f.write(str(row.get("message", "")) + "\n\n")
            f.write("SUCCESS:\n")
            f.write(str(row.get("success", "")) + "\n\n")
            f.write("ERROR:\n")
            f.write(str(row.get("error", "")) + "\n\n")
            f.write("RAW LOG:\n")
            f.write(str(row.get("raw_log", "")))

def save_parameter_impact_results(rows, output_path="parameter_impact_results.txt"):
    fieldnames = [
        "key_T",
        "first_threshold_S1",
        "candidate_groups",
        "attempted_groups",
        "possible_stego_objects_total",
        "possible_stego_objects_max",
        "success",
        "sequence_number",
        "stego_file",
        "n_words_cover",
        "secret_bits",
        "triplet_size",
        "ascii_coordinate_size",
        "ADS",
        "effective_ER",
        "effective_ER_logical",
        "plain_reconstruction_size_bytes",
        "encrypted_reconstruction_size_bytes",
        "encryption_overhead_bytes",
        "encryption_expansion_ratio",
        "stego_file_size_bytes",
        "sequence_number_size_bytes",
        "secure_payload_efficiency",
        "error",
    ]
    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()

        for row in rows:
            writer.writerow({
                "key_T": row.get("key_T", ""),
                "first_threshold_S1": row.get("first_threshold_S1", ""),
                "candidate_groups": row.get("candidate_groups", ""),
                "attempted_groups": row.get("attempted_groups", ""),
                "possible_stego_objects_total": row.get("possible_stego_objects_total", ""),
                "possible_stego_objects_max": row.get("possible_stego_objects_max", ""),
                "success": row.get("success", ""),
                "sequence_number": row.get("sequence_number", ""),
                "secret_bits": row.get("secret_bits", ""),
                "triplet_size": row.get("triplet_size", ""),
                "ascii_coordinate_size": row.get("ascii_coordinate_size", ""),
                "ADS": row.get("ADS", ""),
                "error": row.get("error", ""),
                "stego_file": row.get("stego_file", ""),
                "n_words_cover": row.get("n_words_cover", ""),
                "effective_ER": row.get("effective_ER", ""),
                "effective_ER_logical": row.get("effective_ER_logical", ""),
                "plain_reconstruction_size_bytes": row.get("plain_reconstruction_size_bytes", ""),
                "encrypted_reconstruction_size_bytes": row.get("encrypted_reconstruction_size_bytes", ""),
                "encryption_overhead_bytes": row.get("encryption_overhead_bytes", ""),
                "encryption_expansion_ratio": row.get("encryption_expansion_ratio", ""),
                "stego_file_size_bytes": row.get("stego_file_size_bytes", ""),
                "sequence_number_size_bytes": row.get("sequence_number_size_bytes", ""),
                "secure_payload_efficiency": row.get("secure_payload_efficiency", ""),
            })

def normalize_secret_message(secret_message):
    """
    Normalise le message secret comme les mots du Word Rank Map :
    - minuscules
    - suppression de la ponctuation
    - conservation uniquement des mots
    """
    import re
    return re.findall(r"\w+", secret_message.lower())


def patch_user_inputs(secret_message, key, first_threshold):
    """
    Remplace la saisie clavier get_secret_and_threshold(...)
    par des valeurs automatiques pour l'expérimentation.
    """

    secret_words = normalize_secret_message(secret_message)

    def fake_get_secret_and_threshold(number_of_word):
        return key, first_threshold, secret_words.copy()

    stegomain.new_hiding.get_secret_and_threshold = fake_get_secret_and_threshold
def plot_parameter_impact(rows, output_path="parameter_impact_analysis.jpg"):
    """
    Crée un diagramme montrant l'impact de T et S1 sur :
    - le nombre de sous-groupes candidats
    - le nombre total d'objets stego possibles
    - le nombre de groupes effectivement testés
    """

    valid_rows = [r for r in rows if r.get("success")]

    if not valid_rows:
        print("No successful rows available for plotting.")
        return

    labels = [
        f"T={r['key_T']}, S1={r['first_threshold_S1']}"
        for r in valid_rows
    ]

    candidate_groups = [r.get("candidate_groups", 0) for r in valid_rows]
    possible_objects = [r.get("possible_stego_objects_total", 0) for r in valid_rows]
    attempted_groups = [r.get("attempted_groups", 0) for r in valid_rows]

    x = range(len(valid_rows))
    width = 0.25

    plt.figure(figsize=(14, 7))

    plt.bar([i - width for i in x], candidate_groups, width=width, label="Candidate groups")
    plt.bar(list(x), possible_objects, width=width, label="Possible stego-objects")
    plt.bar([i + width for i in x], attempted_groups, width=width, label="Attempted groups")

    plt.xticks(list(x), labels, rotation=45, ha="right")
    plt.ylabel("Count")
    plt.title("Impact of key T and first threshold S1 on stego-object selection")
    plt.legend()
    plt.tight_layout()

    plt.savefig(output_path, dpi=300)
    plt.close()


def run_auxiliary_data_campaign(
    messages_path="messages_secret.txt",
    directory="public directory4",
    key=60,
    first_threshold=10
):
    messages = read_messages(messages_path)

    rows = []

    for message in messages:
        print(f"Running ADS experiment for message: {message[:60]}...")
        row = run_hiding_once(
            secret_message=message,
            key=key,
            first_threshold=first_threshold,
            directory=directory
        )
        rows.append(row)

    save_auxiliary_results(rows)
    save_debug_logs(rows)
    return rows


def run_parameter_impact_campaign(
    messages_path="messages_secret.txt",
    directory="public directory4"
):
    messages = read_messages(messages_path)

    first_message = messages[0]

    keys = [8, 10, 20, 30, 40, 50, 60, 100]
    thresholds = [2, 4, 6, 8, 10, 20, 50, 100]

    rows = []

    for key in keys:
        for first_threshold in thresholds:
            print(f"Running parameter impact experiment: T={key}, S1={first_threshold}")
            row = run_hiding_once(
                secret_message=first_message,
                key=key,
                first_threshold=first_threshold,
                directory=directory
            )
            rows.append(row)

    save_parameter_impact_results(rows)
    plot_parameter_impact(rows)

    return rows


def main():
    print("========== CAMPAIGN 1: AUXILIARY DATA SIZE ==========")
    run_auxiliary_data_campaign(
        messages_path="messages_secret.txt",
        directory="public directory1",
        key=60,
        first_threshold=10
    )

    print("========== CAMPAIGN 2: PARAMETER IMPACT ==========")
    run_parameter_impact_campaign(
        messages_path="messages_secret.txt",
        directory="public directory1"
    )

    print("Experiments finished.")
    print("Generated files:")
    print("- auxiliary_data_results.txt")
    print("- parameter_impact_results.txt")
    print("- parameter_impact_analysis.jpg")

# ============================================================
# DEDICATED EXPERIMENT:
# THEORETICALLY INFINITE MESSAGE-LENGTH CAPACITY
# ============================================================

INFINITE_CAPACITY_OUTPUT_DIR = "infinite_capacity_outputs"
INFINITE_CAPACITY_PRIVATE_DIR = os.path.join(
    INFINITE_CAPACITY_OUTPUT_DIR,
    "private_directory"
)

os.makedirs(INFINITE_CAPACITY_OUTPUT_DIR, exist_ok=True)
os.makedirs(INFINITE_CAPACITY_PRIVATE_DIR, exist_ok=True)


def configure_infinite_capacity_output_files():
    """
    Redirect reconstruction files to experiment-specific filenames.
    This prevents this campaign from overwriting reconstruction files
    generated by previous experiments.
    """
    plain_path = os.path.join(
        INFINITE_CAPACITY_PRIVATE_DIR,
        "infinite_capacity_reconstruction.json"
    )
    encrypted_path = os.path.join(
        INFINITE_CAPACITY_PRIVATE_DIR,
        "infinite_capacity_reconstruction.enc.json"
    )

    # Patch module-level paths when the current main.py exposes them.
    if hasattr(stegomain, "PLAIN_RECONSTRUCTION_FILE"):
        stegomain.PLAIN_RECONSTRUCTION_FILE = plain_path

    if hasattr(stegomain, "ENCRYPTED_RECONSTRUCTION_FILE"):
        stegomain.ENCRYPTED_RECONSTRUCTION_FILE = encrypted_path

    return plain_path, encrypted_path


def get_infinite_capacity_crypto_file_sizes():
    plain_path = os.path.join(
        INFINITE_CAPACITY_PRIVATE_DIR,
        "infinite_capacity_reconstruction.json"
    )
    encrypted_path = os.path.join(
        INFINITE_CAPACITY_PRIVATE_DIR,
        "infinite_capacity_reconstruction.enc.json"
    )

    plain_size = os.path.getsize(plain_path) if os.path.isfile(plain_path) else None
    encrypted_size = os.path.getsize(encrypted_path) if os.path.isfile(encrypted_path) else None

    overhead = None
    ratio = None

    if plain_size is not None and encrypted_size is not None:
        overhead = encrypted_size - plain_size
        ratio = encrypted_size / plain_size if plain_size > 0 else None

    return {
        "plain_reconstruction_size_bytes": plain_size,
        "encrypted_reconstruction_size_bytes": encrypted_size,
        "encryption_overhead_bytes": overhead,
        "encryption_expansion_ratio": ratio,
    }


def _build_repeated_message_from_word_matrix(directory, key, target_length_words):
    """
    Build a message of exactly target_length_words by repeatedly reusing
    words already represented in the actual Word Matrix.

    The repository, T and S1 remain fixed.
    """
    reset_stego_objects(directory)

    _, sorted_total = stegomain.new_hiding.list_words_by_occurrences()

    tuples = [
        (index, word, occurrence)
        for index, (word, occurrence) in enumerate(sorted_total, start=1)
    ]

    matrix = stegomain.new_hiding.create_word_matrix_from_tuples(key, tuples)

    vocabulary = []
    seen = set()

    for row in matrix:
        for word in row:
            if word is None:
                continue
            w = str(word).strip().lower()
            if w and w not in seen:
                seen.add(w)
                vocabulary.append(w)

    if not vocabulary:
        raise ValueError("The Word Matrix does not contain any usable word.")

    repeated_words = [
        vocabulary[i % len(vocabulary)]
        for i in range(target_length_words)
    ]

    return " ".join(repeated_words), len(vocabulary)


def run_infinite_capacity_hiding_once(secret_message, key, first_threshold, directory):
    """
    Reuses the existing hiding campaign while redirecting all reconstruction
    outputs to experiment-specific files.
    """
    configure_infinite_capacity_output_files()

    row = run_hiding_once(
        secret_message=secret_message,
        key=key,
        first_threshold=first_threshold,
        directory=directory
    )

    # Re-read crypto sizes from the dedicated files.
    crypto_sizes = get_infinite_capacity_crypto_file_sizes()
    for name, value in crypto_sizes.items():
        row[name] = "" if value is None else value

    encrypted_size = crypto_sizes["encrypted_reconstruction_size_bytes"]

    if encrypted_size is not None and row.get("stego_file"):
        try:
            stego_file_path = resolve_stego_file_path(directory, row["stego_file"])
            stego_file_size_bytes = os.path.getsize(stego_file_path)
            sequence_number_size_bytes = len(
                str(row.get("sequence_number", "")).encode("utf-8")
            )
            secret_bits = row.get("secret_bits", 0)

            total_transmitted_bits = 8 * (
                stego_file_size_bytes
                + sequence_number_size_bytes
                + encrypted_size
            )

            row["stego_file_size_bytes"] = stego_file_size_bytes
            row["sequence_number_size_bytes"] = sequence_number_size_bytes
            row["secure_payload_efficiency"] = (
                secret_bits / total_transmitted_bits
                if total_transmitted_bits > 0 else ""
            )
        except Exception as e:
            if not row.get("error"):
                row["error"] = f"Infinite-capacity post-processing warning: {e}"

    return row


def save_infinite_capacity_results(rows):
    output_path = os.path.join(
        INFINITE_CAPACITY_OUTPUT_DIR,
        "infinite_capacity_results.txt"
    )

    fieldnames = [
        "reuse_factor",
        "matrix_distinct_words",
        "message_length_words",
        "message_to_vocabulary_ratio",
        "key_T",
        "first_threshold_S1",
        "success",
        "stego_file",
        "n_words_cover",
        "secret_bits",
        "plain_reconstruction_size_bytes",
        "encrypted_reconstruction_size_bytes",
        "encryption_overhead_bytes",
        "encryption_expansion_ratio",
        "secure_payload_efficiency",
        "candidate_groups",
        "attempted_groups",
        "possible_stego_objects_total",
        "error",
    ]

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()

        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})

    return output_path


def save_infinite_capacity_debug_logs(rows):
    folder = os.path.join(
        INFINITE_CAPACITY_OUTPUT_DIR,
        "infinite_capacity_debug_logs"
    )
    os.makedirs(folder, exist_ok=True)

    for row in rows:
        factor = str(row.get("reuse_factor", "unknown")).replace(".", "_")
        path = os.path.join(
            folder,
            f"infinite_capacity_factor_{factor}_debug.txt"
        )

        with open(path, "w", encoding="utf-8") as f:
            f.write("REUSE FACTOR:\n" + str(row.get("reuse_factor", "")) + "\n\n")
            f.write("MATRIX DISTINCT WORDS:\n" + str(row.get("matrix_distinct_words", "")) + "\n\n")
            f.write("MESSAGE LENGTH (WORDS):\n" + str(row.get("message_length_words", "")) + "\n\n")
            f.write("SUCCESS:\n" + str(row.get("success", "")) + "\n\n")
            f.write("STEGO-FILE:\n" + str(row.get("stego_file", "")) + "\n\n")
            f.write("ERROR:\n" + str(row.get("error", "")) + "\n\n")
            f.write("RAW LOG:\n" + str(row.get("raw_log", "")))

    return folder


def plot_infinite_capacity_results(rows):
    output_path = os.path.join(
        INFINITE_CAPACITY_OUTPUT_DIR,
        "infinite_capacity_message_scalability.jpg"
    )

    successful_rows = [r for r in rows if r.get("success")]

    if not successful_rows:
        print("No successful rows available for infinite-capacity plotting.")
        return None

    factors = [r["reuse_factor"] for r in successful_rows]
    message_lengths = [r["message_length_words"] for r in successful_rows]
    vocabulary_sizes = [r["matrix_distinct_words"] for r in successful_rows]

    plt.figure(figsize=(10, 6))
    plt.plot(
        factors,
        message_lengths,
        marker="o",
        label="Secret message length"
    )
    plt.plot(
        factors,
        vocabulary_sizes,
        marker="s",
        label="Distinct Word Matrix words"
    )
    plt.xlabel("Reuse factor")
    plt.ylabel("Number of words")
    plt.title("Message-length scalability beyond nominal Word Matrix size")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

    return output_path


def run_theoretical_infinite_capacity_campaign(
    directory,
    key,
    first_threshold,
    reuse_factors=(1, 2, 5, 10, 20, 50)
):
    """
    Keep the public repository, T and S1 fixed while increasing only the
    secret-message length through repeated Word Matrix references.
    """
    rows = []

    _, matrix_distinct_words = _build_repeated_message_from_word_matrix(
        directory=directory,
        key=key,
        target_length_words=1
    )

    print("========== THEORETICALLY INFINITE CAPACITY EXPERIMENT ==========")
    print(f"Fixed public directory: {directory}")
    print(f"T={key}, S1={first_threshold}")
    print(f"Distinct usable Word Matrix words: {matrix_distinct_words}")

    for factor in reuse_factors:
        target_length = max(
            1,
            int(round(matrix_distinct_words * factor))
        )

        secret_message, confirmed_vocabulary_size = (
            _build_repeated_message_from_word_matrix(
                directory=directory,
                key=key,
                target_length_words=target_length
            )
        )

        print(
            f"\nRunning factor={factor}x | "
            f"message_length={target_length} words"
        )

        row = run_infinite_capacity_hiding_once(
            secret_message=secret_message,
            key=key,
            first_threshold=first_threshold,
            directory=directory
        )

        row["reuse_factor"] = factor
        row["matrix_distinct_words"] = confirmed_vocabulary_size
        row["message_to_vocabulary_ratio"] = (
            row["message_length_words"] / confirmed_vocabulary_size
            if confirmed_vocabulary_size > 0 else ""
        )

        rows.append(row)

    results_file = save_infinite_capacity_results(rows)
    logs_folder = save_infinite_capacity_debug_logs(rows)
    figure_file = plot_infinite_capacity_results(rows)

    print("\nExperiment finished.")
    print("Dedicated outputs only:")
    print(f"- {results_file}")
    print(f"- {figure_file}")
    print(f"- {logs_folder}/")
    print(
        "- "
        + os.path.join(
            INFINITE_CAPACITY_PRIVATE_DIR,
            "infinite_capacity_reconstruction.json"
        )
    )
    print(
        "- "
        + os.path.join(
            INFINITE_CAPACITY_PRIVATE_DIR,
            "infinite_capacity_reconstruction.enc.json"
        )
    )

    return rows


# ============================================================
# EXPERIMENT CONFIGURATION
# ============================================================
# IMPORTANT:
# Set DIRECTORY to the exact repository used for the capacity experiment.
# T and S1 remain fixed throughout the full campaign.

DIRECTORY = "public directory1"
KEY_T = 10
FIRST_THRESHOLD_S1 = 2

if __name__ == "__main__":
    run_theoretical_infinite_capacity_campaign(
        directory=DIRECTORY,
        key=KEY_T,
        first_threshold=FIRST_THRESHOLD_S1,
        reuse_factors=(1, 2, 5, 10, 20, 50)
    )
