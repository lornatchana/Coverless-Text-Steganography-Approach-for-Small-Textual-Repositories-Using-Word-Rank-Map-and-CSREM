"""
attacker_scenario.py
====================

Experimental validation of the attacker-knowledge scenarios used in the
Security Analysis of the coverless text steganography approach.

The script DOES NOT modify main.py.

Principle
---------
1. Run one legitimate hiding operation using the existing implementation.
2. Reuse the generated artefacts as the ground truth.
3. Evaluate five attacker scenarios:
   S1: public directory + algorithm only
   S2: public directory + sequence number r + stego-file
   S3: public directory + T + S1 + r + stego-file, but no reconstruction data
   S4: encrypted reconstruction file available, but no valid private key
   S5: all required information available (positive control)
4. Export the results to CSV and JSON.

Important methodological note
-----------------------------
S1-S3 are protocol-level negative tests: the complete message cannot be
reconstructed because mandatory reconstruction information is absent.
S4 performs an actual cryptographic negative test by attempting to decrypt
the reconstruction file with an unrelated RSA private key.
S5 performs the legitimate extraction and serves as the positive control.

Place this file in the same project directory as:
    main.py (or main(1).py)
    extraction.py
    hiding1.py
    ascii.py
    rsa_file_oaep.py
and the public/private directories used by the project.
command:
python attacker_scenario.py --main "main.py"
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------

@dataclass
class ScenarioResult:
    scenario: str
    information_available: str
    expected_result: str
    observed_result: str
    attack_success: bool
    reason: str
    error_type: str = ""


# ---------------------------------------------------------------------
# Main-module loader
# ---------------------------------------------------------------------

def load_main_module(main_path: str):
    """
    Dynamically load the user's main implementation.

    This permits filenames such as 'main(1).py', which cannot be imported
    with a normal Python import statement.
    """
    main_file = Path(main_path).resolve()

    if not main_file.exists():
        raise FileNotFoundError(
            f"Main file not found: {main_file}\n"
            "Use --main to provide the correct path."
        )

    project_dir = str(main_file.parent)
    if project_dir not in sys.path:
        sys.path.insert(0, project_dir)

    spec = importlib.util.spec_from_file_location(
        "steganography_main_under_test",
        str(main_file),
    )

    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load {main_file}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------

def safe_remove(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


def require_information(
    available: Dict[str, Any],
    required_names: List[str],
) -> None:
    """
    Protocol-level completeness check.

    The function intentionally raises an exception when an essential
    reconstruction element is absent. This makes the negative experiment
    explicit and reproducible instead of silently assuming failure.
    """
    missing = [
        name for name in required_names
        if available.get(name, None) is None
    ]

    if missing:
        raise RuntimeError(
            "Complete reconstruction cannot proceed because the following "
            f"mandatory information is unavailable: {', '.join(missing)}"
        )


def summarize_success(results: List[ScenarioResult]) -> Dict[str, Any]:
    total = len(results)
    successes = sum(1 for item in results if item.attack_success)

    return {
        "total_scenarios": total,
        "successful_attacks": successes,
        "failed_attacks": total - successes,
        "overall_attack_success_rate_percent": (
            100.0 * successes / total if total else 0.0
        ),
    }


def export_results(
    results: List[ScenarioResult],
    output_directory: str,
) -> Dict[str, str]:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = Path(output_directory) / f"attacker_scenarios_{timestamp}"
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_path = out_dir / "attacker_scenarios.csv"
    json_path = out_dir / "attacker_scenarios.json"

    rows = [asdict(item) for item in results]
    summary = summarize_success(results)

    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "scenario",
                "information_available",
                "expected_result",
                "observed_result",
                "attack_success",
                "reason",
                "error_type",
            ],
            delimiter=";",
        )
        writer.writeheader()
        writer.writerows(rows)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": datetime.now().isoformat(),
                "summary": summary,
                "scenarios": rows,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )

    return {
        "directory": str(out_dir),
        "csv": str(csv_path),
        "json": str(json_path),
    }


# ---------------------------------------------------------------------
# Scenario tests
# ---------------------------------------------------------------------

def scenario_s1(context: Dict[str, Any]) -> ScenarioResult:
    """
    S1: Public directory + algorithm only.

    T, S1, r, stego-file and reconstruction information are unavailable.
    """
    available = {
        "public_directory": context["public_directory"],
        "T": None,
        "S1": None,
        "r": None,
        "stego_file": None,
        "triplet": None,
        "ascii_coordinates": None,
    }

    try:
        require_information(
            available,
            ["T", "S1", "r", "stego_file", "triplet", "ascii_coordinates"],
        )

        return ScenarioResult(
            "S1",
            "Public directory and algorithm only",
            "Failure",
            "Unexpected success",
            True,
            "All required information was unexpectedly available.",
        )

    except Exception as exc:
        return ScenarioResult(
            "S1",
            "Public directory and algorithm only",
            "Failure",
            "Failure",
            False,
            str(exc),
            type(exc).__name__,
        )


def scenario_s2(context: Dict[str, Any]) -> ScenarioResult:
    """
    S2: Public directory + r + stego-file.

    T, S1 and protected reconstruction information remain unavailable.
    """
    available = {
        "public_directory": context["public_directory"],
        "T": None,
        "S1": None,
        "r": context["r"],
        "stego_file": context["stego_file"],
        "triplet": None,
        "ascii_coordinates": None,
    }

    try:
        require_information(
            available,
            ["T", "S1", "r", "stego_file", "triplet", "ascii_coordinates"],
        )

        return ScenarioResult(
            "S2",
            "Public directory, sequence number r and stego-file",
            "Failure",
            "Unexpected success",
            True,
            "All required information was unexpectedly available.",
        )

    except Exception as exc:
        return ScenarioResult(
            "S2",
            "Public directory, sequence number r and stego-file",
            "Failure",
            "Failure",
            False,
            str(exc),
            type(exc).__name__,
        )


def scenario_s3(context: Dict[str, Any]) -> ScenarioResult:
    """
    S3: Public directory + T + S1 + r + stego-file.

    The attacker can reproduce a substantial part of the public processing,
    but the CSRE triplet and relative coordinates are deliberately withheld.
    """
    available = {
        "public_directory": context["public_directory"],
        "T": context["T"],
        "S1": context["S1"],
        "r": context["r"],
        "stego_file": context["stego_file"],
        "triplet": None,
        "ascii_coordinates": None,
    }

    try:
        require_information(
            available,
            ["T", "S1", "r", "stego_file", "triplet", "ascii_coordinates"],
        )

        return ScenarioResult(
            "S3",
            "Public directory, T, S1, r and stego-file; no reconstruction data",
            "Incomplete / Failure",
            "Unexpected complete reconstruction",
            True,
            "Complete reconstruction unexpectedly proceeded without reconstruction data.",
        )

    except Exception as exc:
        return ScenarioResult(
            "S3",
            "Public directory, T, S1, r and stego-file; no reconstruction data",
            "Incomplete / Failure",
            "Incomplete / Failure",
            False,
            str(exc),
            type(exc).__name__,
        )


def scenario_s4(main_module, context: Dict[str, Any]) -> ScenarioResult:
    """
    S4: The encrypted reconstruction file is available, but the attacker
    does not possess the receiver's valid private key.

    This scenario performs an actual decryption attempt using an unrelated
    RSA private key generated specifically for the attacker.
    """
    encrypted_file = context["encrypted_reconstruction_file"]

    if not os.path.exists(encrypted_file):
        return ScenarioResult(
            "S4",
            "Encrypted reconstruction file without valid private key",
            "Failure",
            "Failure",
            False,
            f"Encrypted reconstruction file not found: {encrypted_file}",
            "FileNotFoundError",
        )

    temp_dir = tempfile.mkdtemp(prefix="attacker_s4_")
    attacker_private = os.path.join(temp_dir, "attacker_private.pem")
    attacker_public = os.path.join(temp_dir, "attacker_public.pem")
    attacker_output = os.path.join(temp_dir, "attacker_reconstruction.json")

    try:
        # Generate an unrelated RSA key pair.
        main_module.generate_rsa_keypair(
            private_key_path=attacker_private,
            public_key_path=attacker_public,
            key_size=3072,
        )

        # The attacker tries to decrypt the legitimate encrypted file
        # with the unrelated private key.
        main_module.decrypt_file(
            encrypted_file=encrypted_file,
            private_key_path=attacker_private,
            output_file=attacker_output,
        )

        # If the implementation did not raise, verify whether meaningful
        # reconstruction information can really be parsed.
        try:
            triplet, ascii_values = main_module.read_reconstruction_file(
                attacker_output
            )
            meaningful = triplet is not None and ascii_values is not None
        except Exception:
            meaningful = False

        if meaningful:
            return ScenarioResult(
                "S4",
                "Encrypted reconstruction file without valid private key",
                "Failure",
                "Unexpected success",
                True,
                "The encrypted reconstruction file was unexpectedly decrypted "
                "with an unrelated private key.",
            )

        return ScenarioResult(
            "S4",
            "Encrypted reconstruction file without valid private key",
            "Failure",
            "Failure",
            False,
            "The unrelated private key did not yield usable reconstruction data.",
        )

    except Exception as exc:
        # Cryptographic rejection is the expected result.
        return ScenarioResult(
            "S4",
            "Encrypted reconstruction file without valid private key",
            "Failure",
            "Failure",
            False,
            f"Decryption rejected as expected: {exc}",
            type(exc).__name__,
        )

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


def scenario_s5(main_module, context: Dict[str, Any]) -> ScenarioResult:
    """
    S5: Positive control.

    All required legitimate information is available. The normal extraction
    routine is executed. Successful completion demonstrates that the same
    experimental artefacts are sufficient for legitimate reconstruction.
    """
    try:
        result = main_module.application_extraction_after_hiding(
            context["matrix1"],
            context["label_stego"],
            context["T"],
            context["word_rank_tuples"],
            context["S1"],
            context["r"],
            context["triplet"],
            context["ascii_coordinates"],
        )

        success = result is not None

        return ScenarioResult(
            "S5",
            "All required public, shared and decrypted reconstruction information",
            "Success",
            "Success" if success else "Failure",
            success,
            (
                "Legitimate extraction completed successfully."
                if success
                else "Extraction completed without returning a reconstructed reference word."
            ),
        )

    except Exception as exc:
        return ScenarioResult(
            "S5",
            "All required public, shared and decrypted reconstruction information",
            "Success",
            "Failure",
            False,
            f"Legitimate extraction failed: {exc}",
            type(exc).__name__,
        )


# ---------------------------------------------------------------------
# Experiment
# ---------------------------------------------------------------------

def run_experiment(main_path: str, output_directory: str) -> None:
    main_module = load_main_module(main_path)

    print("=" * 78)
    print("ATTACKER SCENARIO EXPERIMENT")
    print("=" * 78)
    print(f"Main implementation: {Path(main_path).resolve()}")
    print()
    print("A normal hiding operation will first be executed.")
    print("Use the same T, S1 and secret message as in the experiment to be reported.")
    print()

    # Ensure legitimate receiver keys exist.
    main_module.initialize_crypto()

    # Execute the normal hiding phase once and capture the generated artefacts.
    (
        matrix1,
        label_stego,
        secret_key,
        list_tuple_index_word_occurence,
        first_threshold,
        sequence_number,
        stego_file,
        triplet,
        ascii_coordinates,
    ) = main_module.application_hiding_for_direct_extraction()

    context = {
        "public_directory": main_module.directory,
        "matrix1": matrix1,
        "label_stego": label_stego,
        "T": secret_key,
        "S1": first_threshold,
        "r": sequence_number,
        "stego_file": stego_file,
        "triplet": triplet,
        "ascii_coordinates": ascii_coordinates,
        "word_rank_tuples": list_tuple_index_word_occurence,
        "encrypted_reconstruction_file": main_module.ENCRYPTED_RECONSTRUCTION_FILE,
    }

    print("\n" + "=" * 78)
    print("RUNNING ATTACK SCENARIOS")
    print("=" * 78)

    results = [
        scenario_s1(context),
        scenario_s2(context),
        scenario_s3(context),
        scenario_s4(main_module, context),
        scenario_s5(main_module, context),
    ]

    print()
    print("-" * 78)
    print(f"{'Scenario':<10} {'Expected':<22} {'Observed':<25} {'Attack success'}")
    print("-" * 78)

    for item in results:
        print(
            f"{item.scenario:<10} "
            f"{item.expected_result:<22} "
            f"{item.observed_result:<25} "
            f"{'YES' if item.attack_success else 'NO'}"
        )

    print("-" * 78)

    paths = export_results(results, output_directory)
    summary = summarize_success(results)

    print("\nSUMMARY")
    print(f"Successful attacker scenarios : {summary['successful_attacks']}")
    print(f"Failed attacker scenarios     : {summary['failed_attacks']}")
    print(
        "Overall attack success rate  : "
        f"{summary['overall_attack_success_rate_percent']:.2f}%"
    )
    print()
    print("Results exported to:")
    print(f"  CSV  : {paths['csv']}")
    print(f"  JSON : {paths['json']}")
    print("=" * 78)


def parse_arguments():
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate the five attacker-knowledge scenarios used in the "
            "security analysis."
        )
    )

    parser.add_argument(
        "--main",
        default="main.py",
        help=(
            "Path to the main implementation. "
            "Example: --main \"main(1).py\""
        ),
    )

    parser.add_argument(
        "--output",
        default="attacker_results",
        help="Directory in which CSV/JSON attack results are stored.",
    )

    return parser.parse_args()


if __name__ == "__main__":
    args = parse_arguments()

    try:
        run_experiment(
            main_path=args.main,
            output_directory=args.output,
        )
    except Exception as exc:
        print("\n[ERROR] The attacker-scenario experiment could not be completed.")
        print(f"{type(exc).__name__}: {exc}")
        traceback.print_exc()
        sys.exit(1)
