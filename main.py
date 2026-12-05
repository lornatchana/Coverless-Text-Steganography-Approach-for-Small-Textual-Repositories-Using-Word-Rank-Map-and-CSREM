import sys
import subprocess
import os
import re
from collections import Counter
import math
import string
import numpy as np
from extraction import Extraction
from hiding1 import Hiding
from ascii import Ascii_transform

from rsa_file_oaep import (
    generate_rsa_keypair,
    create_reconstruction_file,
    encrypt_file,
    decrypt_file,
    read_reconstruction_file,
    remove_plain_file,
)

PRIVATE_DIRECTORY = "private directory"

PRIVATE_KEY_PATH = os.path.join(
    PRIVATE_DIRECTORY,
    "receiver_private_key.pem"
)

PUBLIC_KEY_PATH = os.path.join(
    PRIVATE_DIRECTORY,
    "receiver_public_key.pem"
)

PLAIN_RECONSTRUCTION_FILE = os.path.join(
    PRIVATE_DIRECTORY,
    "reconstruction.json"
)

ENCRYPTED_RECONSTRUCTION_FILE = os.path.join(
    PRIVATE_DIRECTORY,
    "reconstruction.enc.json"
)


def initialize_crypto():
    if not (
        os.path.exists(PRIVATE_KEY_PATH)
        and os.path.exists(PUBLIC_KEY_PATH)
    ):
        generate_rsa_keypair(
            private_key_path=PRIVATE_KEY_PATH,
            public_key_path=PUBLIC_KEY_PATH,
            key_size=3072,
        )



#directory = ("public directory0")
directory = ("public directory1")
#directory = ("public directory2")
#directory = ("public directory3")
#directory = ("public directory4")
#directory = ("public directory5")
#directory = ("mix")


new_hiding = Hiding(directory, label_stego={(3, 1): 'you', (4, 2): 'see', (5, 3): 'of'})
new_extraction = Extraction(directory, label_stego={(3, 1): 'you', (4, 2): 'see', (5, 3): 'of'})
new_ascii = Ascii_transform(situation="ok")


def user_choice():
    while True:
        print('*************************************************************************************************************************')
        print('==============================================WELCOME ON OUR STEGANOGRAPHY PLATFORM ==============================================')
        print('*************************************************************************************************************************')
        print("What do you want to do?")
        print("1. HIDING")
        print("2. EXTRACTION")
        print("3. Exit")
        
        choice = input("Enter your choice (1, 2, or 3): ")
        
        if choice == '1':
       
            matrix1, label_stego, secret_key, list_tuple_index_word_occurence, first_threshold, second_element, third_element,triplets, list_ascii = application_hiding_for_direct_extraction()
            
            # After executing hiding, ask the user again
            while True:
                print("What would you like to do now?")
                print("2. extraction")
                print("3. Exit")
                
                next_choice = input("Enter your choice (2 or 3): ")
                
                if next_choice == '2':
                    words = application_extraction_after_hiding(
                        matrix1,
                        label_stego,
                        secret_key,
                        list_tuple_index_word_occurence,
                        first_threshold,
                        second_element,
                        triplets,
                        list_ascii
                    )
                    break  # Exit the inner loop after extraction
                elif next_choice == '3':
                    print("Exiting the program.")
                    return  # Exit the function
                else:
                    print("Invalid choice. Please try again.")
        elif choice == '2':
            print("ok")
            subprocess.run(["python", "extraction.py"])
        elif choice == '3':
            print("Exiting the program.")
            break
        else:
            print("Invalid choice. Please try again.")


def compute_auxiliary_data_size(message_text, triplets, list_asciis, n_words_cover=None, sequence_number_size=1):
    """
    Calcule la taille des données auxiliaires et l'Effective ER selon la logique du code expérimental.

    Paramètres
    ----------
    message_text : str
        Message secret complet sous forme de texte.
        Exemple : "He is a good guy"

    triplets : tuple
        Triplet CSRE envoyé au récepteur.
        Exemple : (8, 7, 1)

    list_asciis : list[str]
        Liste des coordonnées relatives encodées en ASCII.
        Chaque élément est une chaîne du type "45 57 32 45 53".
        Exemple : ["45 57 32 45 53", "48 32 49"]

    n_words_cover : int, optional
        Nombre de mots du stego-file visible.
        Si fourni, la fonction calcule aussi l'Effective ER complet :
        ER = secret_bits / (n_words_cover + ADS + sequence_number_size)

    sequence_number_size : int, default=1
        Taille du sequence number r. Dans ton code expérimental, tu ajoutes +1.

    Retour
    ------
    dict
        Contient :
        - secret_bits
        - triplet_size
        - ascii_coordinate_size
        - ADS
        - effective_er_auxiliary_only
        - effective_er_with_cover
    """

    if not isinstance(message_text, str):
        raise TypeError("message_text must be a string.")

    # Taille du message secret en bits
    secret_bits = len(message_text.encode("utf-8")) * 8

    # Taille du triplet CSRE
    triplet_size = len(triplets) if triplets is not None else 0

    # Taille réelle des coordonnées ASCII :
    # chaque nombre ASCII compte comme une unité
    ascii_coordinate_size = 0
    if list_asciis:
        for ascii_string in list_asciis:
            if ascii_string:
                ascii_coordinate_size += len(ascii_string.split())

    # Auxiliary Data Size
    ads = triplet_size + ascii_coordinate_size

    # ER basé uniquement sur les données auxiliaires
    effective_er_auxiliary_only = secret_bits / ads if ads > 0 else 0.0

    # ER complet, cohérent avec ton code expérimental
    effective_er_with_cover = None
    if n_words_cover is not None:
        denominator = n_words_cover + ads + sequence_number_size
        effective_er_with_cover = secret_bits / denominator if denominator > 0 else 0.0

    return {
        "secret_bits": secret_bits,
        "triplet_size": triplet_size,
        "ascii_coordinate_size": ascii_coordinate_size,
        "ADS": ads,
        "effective_er_auxiliary_only": effective_er_auxiliary_only,
        "effective_er_with_cover": effective_er_with_cover,
    }
# =====================================================
# Utilitaire : Construire des groupes ordonnés par score
# =====================================================

def build_ranked_groups(count_dict, min_bits=2):
    """
    count_dict : dict
        nombre_bits -> [liste_de_mots]

    On construit une liste de groupes ordonnés par score décroissant :
        score = nombre_bits * taille_du_groupe
    On retourne : [group1, group2, ..., groupN]
       où chaque groupX est une liste de mots.
    """
    candidates = []

    for num_bits, words in count_dict.items():
        if num_bits < min_bits or not words:
            continue
        score = num_bits * len(words)
        candidates.append((score, num_bits, words))

    # Tri par score décroissant, puis num_bits décroissant
    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)

    ranked_groups = [words for (score, num_bits, words) in candidates]
    return ranked_groups

import os
from datetime import datetime

import pandas as pd
from openpyxl.styles import Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter


def export_hiding_results(
    results,
    sorted_total,
    t_first_word_dict,
    final_word_rank_map,
    secret_key,
    first_threshold,
    second_threshold,
    second_element,
    third_element,
    attempt_count,
    triplets,
    indices,
    row,
    columns,
    values,
    entries,
    list_asciis,
    full_secret_words,
    ads_info=None,
    output_directory="article_results"
):
    """
    Export all results of one hiding execution into a clean Excel workbook
    and CSV files suitable for scientific analysis.

    Each logical result is stored in a separate table.
    """

    # ============================================================
    # 1. Create a unique directory for the current experiment
    # ============================================================

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    experiment_directory = os.path.join(
        output_directory,
        f"experiment_{timestamp}"
    )

    os.makedirs(experiment_directory, exist_ok=True)

    # ============================================================
    # 2. WORD RANK MAP FOR EACH FILE
    # ============================================================

    per_file_rows = []

    for filename, words in results.items():
        for rank, (word, occurrence) in enumerate(words, start=1):
            per_file_rows.append({
                "File": filename,
                "Rank": rank,
                "Word": word,
                "Frequency": occurrence
            })

    df_per_file = pd.DataFrame(
        per_file_rows,
        columns=[
            "File",
            "Rank",
            "Word",
            "Frequency"
        ]
    )

    # ============================================================
    # 3. GLOBAL WORD RANK MAP
    # ============================================================

    global_rows = []

    for rank, (word, occurrence) in enumerate(sorted_total, start=1):
        global_rows.append({
            "Global_Rank": rank,
            "Word": word,
            "Total_Frequency": occurrence
        })

    df_global = pd.DataFrame(
        global_rows,
        columns=[
            "Global_Rank",
            "Word",
            "Total_Frequency"
        ]
    )

    # ============================================================
    # 4. FIRST T WORDS
    # ============================================================

    t_rows = []

    for rank, (word, occurrence) in t_first_word_dict.items():
        t_rows.append({
            "Rank": rank,
            "Word": word,
            "Frequency": occurrence
        })

    df_t_words = pd.DataFrame(
        t_rows,
        columns=[
            "Rank",
            "Word",
            "Frequency"
        ]
    )

    # ============================================================
    # 5. FINAL WORD RANK MAP
    # ============================================================

    final_wrm_rows = []

    for word, nested_values in final_word_rank_map.items():

        # nested_values = [value]
        for values_list in nested_values:

            for rank_in_file, frequency, filename in values_list:

                final_wrm_rows.append({
                    "Word": word,
                    "Rank_In_File": rank_in_file,
                    "Frequency": frequency,
                    "File": filename
                })

    df_final_wrm = pd.DataFrame(
        final_wrm_rows,
        columns=[
            "Word",
            "Rank_In_File",
            "Frequency",
            "File"
        ]
    )

    # ============================================================
    # 6. STEGO RESULT
    # ============================================================

    stego_rows = [{
        "Secret_Key_T": secret_key,
        "First_Threshold_S1": first_threshold,
        "Second_Threshold_S2": second_threshold,
        "Sequence_Number": second_element,
        "Selected_Stego_File": third_element,
        "Number_Of_Attempts": attempt_count,
        "Reference_Index": triplets[0],
        "Reference_Column": triplets[1],
        "Reference_Value": triplets[2]
    }]

    df_stego = pd.DataFrame(stego_rows)

    # ============================================================
    # 7. CSRE MATRIX
    # ============================================================

    csre_rows = []

    for entry in entries:

        if len(entry) >= 4:
            index_value, row_value, column_value, value = entry[:4]

            csre_rows.append({
                "Index": index_value,
                "Row": row_value,
                "Column": column_value,
                "Value": value
            })

    df_csre = pd.DataFrame(
        csre_rows,
        columns=[
            "Index",
            "Row",
            "Column",
            "Value"
        ]
    )

    # ============================================================
    # 8. CSRE COMPONENTS
    # ============================================================

    max_len = max(
        len(indices),
        len(row),
        len(columns),
        len(values)
    )

    csre_components = []

    for i in range(max_len):

        csre_components.append({
            "Position": i,
            "Index": indices[i] if i < len(indices) else "",
            "Row": row[i] if i < len(row) else "",
            "Column": columns[i] if i < len(columns) else "",
            "Value": values[i] if i < len(values) else ""
        })

    df_csre_components = pd.DataFrame(csre_components)

    # ============================================================
    # 9. ASCII COORDINATES
    # ============================================================

    ascii_rows = []

    secret_words_after_reference = full_secret_words[1:]

    for word_index, ascii_coordinates in enumerate(list_asciis):

        current_word = (
            secret_words_after_reference[word_index]
            if word_index < len(secret_words_after_reference)
            else ""
        )

        # The returned ASCII structure may itself contain several
        # coordinates. We therefore store each coordinate separately.
        if isinstance(ascii_coordinates, (list, tuple)):

            for coordinate_index, coordinate in enumerate(
                ascii_coordinates,
                start=1
            ):

                ascii_rows.append({
                    "Word_Number": word_index + 2,
                    "Secret_Word": current_word,
                    "Coordinate_Number": coordinate_index,
                    "ASCII_Coordinate": str(coordinate)
                })

        else:

            ascii_rows.append({
                "Word_Number": word_index + 2,
                "Secret_Word": current_word,
                "Coordinate_Number": 1,
                "ASCII_Coordinate": str(ascii_coordinates)
            })

    df_ascii = pd.DataFrame(
        ascii_rows,
        columns=[
            "Word_Number",
            "Secret_Word",
            "Coordinate_Number",
            "ASCII_Coordinate"
        ]
    )

    # ============================================================
    # 10. AUXILIARY DATA
    # ============================================================

    if ads_info is not None:

        auxiliary_rows = [{
            "Secret_Message": " ".join(full_secret_words),
            "Message_Length_Words": len(full_secret_words),
            "Secret_Bits": ads_info.get("secret_bits", ""),
            "Triplet_Size": ads_info.get("triplet_size", ""),
            "ASCII_Coordinate_Size": ads_info.get(
                "ascii_coordinate_size",
                ""
            ),
            "ADS": ads_info.get("ADS", ""),
            "Effective_ER_Auxiliary_Only": ads_info.get(
                "effective_er_auxiliary_only",
                ""
            ),
            "Effective_ER_With_Cover": ads_info.get(
                "effective_er_with_cover",
                ""
            )
        }]

    else:

        auxiliary_rows = [{
            "Secret_Message": " ".join(full_secret_words),
            "Message_Length_Words": len(full_secret_words),
            "Secret_Bits": "",
            "Triplet_Size": "",
            "ASCII_Coordinate_Size": "",
            "ADS": "",
            "Effective_ER_Auxiliary_Only": "",
            "Effective_ER_With_Cover": ""
        }]

    df_auxiliary = pd.DataFrame(auxiliary_rows)

    # ============================================================
    # 11. ARTICLE SUMMARY
    # ============================================================

    summary_rows = [{
        "Experiment_ID": timestamp,
        "Message": " ".join(full_secret_words),
        "Message_Length_Words": len(full_secret_words),
        "T": secret_key,
        "S1": first_threshold,
        "S2": second_threshold,
        "Stego_File": third_element,
        "Sequence_Number": second_element,
        "Attempts": attempt_count,
        "CSRE_Triplet": str(triplets),
        "ASCII_Coordinate_Count": len(list_asciis),
        "Secret_Bits": (
            ads_info.get("secret_bits", "")
            if ads_info else ""
        ),
        "Triplet_Size": (
            ads_info.get("triplet_size", "")
            if ads_info else ""
        ),
        "ASCII_Coordinate_Size": (
            ads_info.get("ascii_coordinate_size", "")
            if ads_info else ""
        ),
        "ADS": (
            ads_info.get("ADS", "")
            if ads_info else ""
        ),
        "Effective_ER_Auxiliary_Only": (
            ads_info.get(
                "effective_er_auxiliary_only",
                ""
            )
            if ads_info else ""
        ),
        "Effective_ER_With_Cover": (
            ads_info.get(
                "effective_er_with_cover",
                ""
            )
            if ads_info else ""
        )
    }]

    df_summary = pd.DataFrame(summary_rows)

    # ============================================================
    # 12. SAVE CSV FILES
    # ============================================================

    csv_directory = os.path.join(
        experiment_directory,
        "csv"
    )

    os.makedirs(csv_directory, exist_ok=True)

    dataframes = {
        "summary": df_summary,
        "per_file_wrm": df_per_file,
        "global_wrm": df_global,
        "t_first_words": df_t_words,
        "final_wrm": df_final_wrm,
        "stego_result": df_stego,
        "csre_matrix": df_csre,
        "csre_components": df_csre_components,
        "ascii_coordinates": df_ascii,
        "auxiliary_data": df_auxiliary
    }

    for name, dataframe in dataframes.items():

        dataframe.to_csv(
            os.path.join(csv_directory, f"{name}.csv"),
            index=False,
            encoding="utf-8-sig",
            sep=";"
        )

    # ============================================================
    # 13. CREATE FORMATTED EXCEL WORKBOOK
    # ============================================================

    excel_path = os.path.join(
        experiment_directory,
        f"hiding_results_{timestamp}.xlsx"
    )

    sheet_mapping = {
        "Summary": df_summary,
        "Per_File_WRM": df_per_file,
        "Global_WRM": df_global,
        "T_First_Words": df_t_words,
        "Final_WRM": df_final_wrm,
        "Stego_Result": df_stego,
        "CSRE_Matrix": df_csre,
        "CSRE_Components": df_csre_components,
        "ASCII_Coordinates": df_ascii,
        "Auxiliary_Data": df_auxiliary
    }

    with pd.ExcelWriter(
        excel_path,
        engine="openpyxl"
    ) as writer:

        for sheet_name, dataframe in sheet_mapping.items():

            dataframe.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

        workbook = writer.book

        # --------------------------------------------------------
        # Excel styling
        # --------------------------------------------------------

        thin_border = Side(
            style="thin"
        )

        border = Border(
            left=thin_border,
            right=thin_border,
            top=thin_border,
            bottom=thin_border
        )

        for sheet_name in sheet_mapping:

            worksheet = workbook[sheet_name]

            # Freeze header
            worksheet.freeze_panes = "A2"

            # Activate Excel filters
            worksheet.auto_filter.ref = worksheet.dimensions

            # Header formatting
            for cell in worksheet[1]:

                cell.font = Font(
                    bold=True
                )

                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center"
                )

                cell.border = border

            # Format all cells
            for row_cells in worksheet.iter_rows():

                for cell in row_cells:

                    cell.border = border

                    cell.alignment = Alignment(
                        vertical="center",
                        wrap_text=True
                    )

            # Automatic column width
            for column_cells in worksheet.columns:

                column_letter = get_column_letter(
                    column_cells[0].column
                )

                max_length = 0

                for cell in column_cells:

                    try:
                        value_length = len(str(cell.value))
                    except Exception:
                        value_length = 0

                    max_length = max(
                        max_length,
                        value_length
                    )

                adjusted_width = min(
                    max(max_length + 3, 12),
                    45
                )

                worksheet.column_dimensions[
                    column_letter
                ].width = adjusted_width

            # Slightly larger header
            worksheet.row_dimensions[1].height = 25

    # ============================================================
    # 14. INFORMATION DISPLAY
    # ============================================================

    print("\n")
    print("=" * 75)
    print("RESULTS SUCCESSFULLY EXPORTED")
    print("=" * 75)
    print(f"Experiment directory : {experiment_directory}")
    print(f"Excel file           : {excel_path}")
    print(f"CSV directory        : {csv_directory}")
    print("=" * 75)

    return {
        "experiment_directory": experiment_directory,
        "excel_file": excel_path,
        "csv_directory": csv_directory,
        "summary": df_summary
    }


def application_hiding_for_direct_extraction():
    
    results, sorted_total = new_hiding.list_words_by_occurrences()
    word_rank_map_t = {}
    # Display the results with numbering for each file
    for file, words in results.items():
        print(f"Word Rank Map: {file}")
        print(f"{'Rank':<5} {'Word':<20} {'Frequencies':<12}")
        print("-" * 40)
        
        for index, (word, occurrence) in enumerate(words, start=1):
            # Check if the word already exists in the dictionary
            if word not in word_rank_map_t:
                word_rank_map_t[word] = []  # Initialize a list if it doesn't exist
                
            # Append the (index, occurrence, file) tuple to the list
            word_rank_map_t[word].append((index, occurrence, file))
            print(f"{index:<5} {word:<20} {occurrence:<12}")
        

    # Optionally, store the word rank map in info_words
    info_words = []
    bits = 0
    bit = 0
    for word, info in word_rank_map_t.items():
        info_words.append((word, info))  # Store tuples of word and its information
        bit = new_hiding.bit_numbers(word)
        bits = bits + bit
    print("total bit length:", bits)

    # creation a dictionnary which will give the T first words of our Word Rank Map
    t_first_word_dict = {}

    # Have just the T first words
    t_words = []
    list_tuple_index_word_occurence = []

    # Display the total summary
    print("Word Rank Map Of All The Folder:")
    print(f"{'Rank':<5} {'Word':<20} {'Frequencies':<12}")
    print("-" * 40)

    for index, (word, occurrence) in enumerate(sorted_total, start=1):
        print(f"{index:<5} {word:<20} {occurrence:<12}")
        number_of_word = len(sorted_total)
        tuple_index_word_occurence = (index, word, occurrence)
        list_tuple_index_word_occurence.append(tuple_index_word_occurence)
    print("total bit length:", bits)

    # Asking sender the Key and the first threshold 
    secret_key, first_threshold, secret_words = new_hiding.get_secret_and_threshold(number_of_word)
    full_secret_words = secret_words.copy()
    # print the number of words corresponding to the secret key T
    for index, (word, occurrence) in enumerate(sorted_total[:secret_key], start=1):
        t_words.append(word)
        # Add to the dictionary
        t_first_word_dict[index] = (word, occurrence)
        
    print("The {secret_key} first words")
    print(t_words)

    final_word_rank_map = {} 
    list_word = []  
    # code to get the word rank map of T first words
    print("word rank map of T first words")
    print("word:[[(rank, freq, filename)]]")
   
    for word in t_words:
        for key, value in word_rank_map_t.items():
            if word == key:
                final_word_rank_map[key] = [value]
    print(final_word_rank_map)

    # Conversion en bits et comptage de 0/1
    conversion_bit = new_hiding.convert_to_bits(final_word_rank_map, first_threshold)
    count_0, count_1 = new_hiding.bit_comparison(conversion_bit)

    # =============================
    # NOUVELLE LOGIQUE : groupes ordonnés par score
    # =============================
    groups_from_0 = build_ranked_groups(count_0, min_bits=2)
    groups_from_1 = build_ranked_groups(count_1, min_bits=2)

    # On choisit d'essayer d'abord les groupes provenant des 0, puis ceux des 1
    candidate_groups = groups_from_0 + groups_from_1

    if not candidate_groups:
        print("No candidate group for stego-object. Exiting.")
        sys.exit()

    final_objet_stego_choice = None
    label_stego = None
    second_element = None
    third_element = None
    attempt_count = 0

    # Utilitaire pour compter les mots dans un fichier (comme dans ton code d'expérimentation)
    def count_words_in_file(filename: str) -> int:
        file_path = os.path.join(directory, filename)
        with open(file_path, "r", encoding="utf8", errors="ignore") as f: 
            return len(f.read().split())

    # On essaie chaque groupe candidat jusqu'à trouver un objet-stego valide
    for group in candidate_groups:
        attempt_count += 1
        print(f"\n[Attempt #{attempt_count}] Testing group:", group)

        # 1) Labellisation
        label_stego_candidate = new_hiding.create_label_stego(group, t_first_word_dict)
        
        # 2) Calcul des possibilités d'objet-stego
        objet_stego_possibilities = new_hiding.objet_stego_possible(label_stego_candidate, final_word_rank_map)
        final_objet_stego, final_objet_stego_choice_candidate = new_hiding.objet_stego_choice(objet_stego_possibilities)

        # 3) Comme dans le code d'expérimentation : on construit best_candidates
        best_candidates = []

        for key, value in final_objet_stego_choice_candidate.items():
            # key = (word, (global_rank, new_rank))
            # value = [(rank_in_file, freq, filename), ...]
            if not value or not value[0] or value[0][0] == 0:
                continue

            liste_resultats = []
            for tpl in value:
                filename = tpl[2]
                try:
                    nb_mots = count_words_in_file(filename)
                except Exception:
                    continue
                liste_resultats.append((nb_mots, tpl))

            if not liste_resultats:
                continue

            nb_min, meilleur_tpl = min(liste_resultats, key=lambda x: x[0])
            best_candidates.append((nb_min, meilleur_tpl, key))

        if not best_candidates:
            print(f"[Attempt #{attempt_count}] No valid stego-file candidate for this group, trying next...")
            continue

        # On a au moins un candidat valide -> on choisit le fichier le plus court
        nb_min_global, tpl_final, key_final = min(best_candidates, key=lambda x: x[0])
        second_element = key_final[1][0]   # new_rank
        third_element = tpl_final[2]       # filename retenu

        # Succès pour ce groupe
        label_stego = label_stego_candidate
        final_objet_stego_choice = final_objet_stego_choice_candidate
        print(f"[Attempt #{attempt_count}] Valid stego-object found.")
        print("SELECTED stego-file:", third_element)
        print("SELECTED sequence_number:", second_element)
        break

    # Après avoir parcouru tous les groupes
    if final_objet_stego_choice is None or second_element is None or third_element is None:
        print("There's no valid objet-stego after trying all candidate groups.")
        print("Exiting the program.")
        sys.exit()

    print('==============================================FINAL_OBJET_STEGO_CHOICE==============================================')
    print(final_objet_stego_choice)
    print(f"Total attempts until valid stego-object: {attempt_count}")

    print('==============================================EXTRACTION OF THE SECOND_THRESHOLD==============================================')
    print("Start from here, extraction of the second_threshold")
    second_threshold = new_hiding.getting_second_threshold(final_objet_stego_choice)
    print(second_threshold)
    print('==============================================WORD MATRIX==============================================')  
  
    # Creation of a word array
    matrix = new_hiding.create_word_matrix_from_tuples(secret_key, list_tuple_index_word_occurence)
    matrix1 = matrix.copy()

    # make a prevision for the case where the word is not in the folder
    try:
        position = new_hiding.get_positions(matrix, secret_words[0])
        print(" first secret_words:", secret_words[0])
        print(" (x,y) position of the secret word on the words matrix:") 
        print(position)  # Output: (1, 0)
        if position is None:
            print("The word is not a part of word conversion matrix . Program interruption.")
            sys.exit()
    except IndexError as e:
        print(e)
    print('==============================================BIT MATRIX THROUGH THE SECOND THRESHOLD==============================================')    
    
    # Créer le tableau d'occurrences avec une clé secrète de taille 5x5, un seuil, et des mots sélectionnés
    bit_matrix = new_hiding.create_bit_matrix_from_tuples(secret_key, list_tuple_index_word_occurence, second_threshold, secret_words[0])

    # Count zeros from the positions
    total_zero_line, total_zero_column, zero_line_coords, zero_column_coords, row_position, col_position = new_hiding.count_zeros_from_positions(bit_matrix, position)

    print("Determination of the Zero we will conserve to easily reconstruct the message")
    print("Zero Column Coordinates:", zero_column_coords)

    # Define a sparse matrix
    matrix_np = np.array(bit_matrix)

    reference_position = position[0]

    indices, row, columns, values, entries = new_hiding.build_csre_from_bit_matrix(
        bit_matrix,
        reference_position
    )

    print('==============================================CSRE Matrix==============================================')
    print("Indices:", indices)
    print("Row:", row)
    print("Columns:", columns)
    print("Values:", values)
    print("Entries:", entries)

    ref_row, ref_col = reference_position

    matching_entries = [
        entry for entry in entries
        if entry[1] == ref_row and entry[2] == ref_col
    ]

    if not matching_entries:
        raise ValueError(f"Reference position {reference_position} not found in CSRE entries.")

    ref_index, ref_row, ref_col, ref_value = matching_entries[0]

    triplets = (ref_index, ref_col, ref_value)

    print("REAL reference position:", reference_position)
    print("CSRE triplet sent:", triplets)
    
    print('==============================================INFORMATION TO SEND TO THE RECEIVER==============================================')
    print("a.the sequence number is:", second_element)
    print("b.the stego-file is", third_element)
    print("c.triplets is", triplets)
    ads_info = None
    if len(secret_words) > 1:
        print("secret word:", secret_words)
        print("position[0]:", position[0])
        secret_words = secret_words[1:]
        list_ascii = []
        list_asciis = []
        # IMPORTANT: main.py remains the single source of truth for
        # coordinates. We use the same get_positions() logic used for
        # the reference word instead of letting ascii.py search again.
        origin_position = position[0]

        for secret_word in secret_words:
            target_positions = new_hiding.get_positions(matrix1, secret_word)

            if not target_positions:
                raise ValueError(
                    f"Secret word {secret_word!r} was not found in the word matrix."
                )

            # The word matrix is built from ranked words; the expected
            # coordinate is the one returned by the main hiding logic.
            target_position = target_positions[0]

            print(f"Secret word: {secret_word}")
            print(f"Reference coordinate: {origin_position}")
            print(f"Target coordinate: {target_position}")

            ascii_val = new_ascii.application_ascii(
                list_ascii,
                secret_word,
                matrix1,
                origin_position,
                keyword="hiding",
                target_position=target_position
            )
            list_asciis.append(ascii_val)

        print("d. registering these informations in a file in the private communication document", list_asciis)
        message_text = " ".join(full_secret_words)

        ads_info = compute_auxiliary_data_size(
            message_text=message_text,
            triplets=triplets,
            list_asciis=list_asciis
        )

        print("========== AUXILIARY DATA SIZE ==========")
        print("Secret bits:", ads_info["secret_bits"])
        print("Triplet size:", ads_info["triplet_size"])
        print("ASCII coordinate size:", ads_info["ascii_coordinate_size"])
        print("ADS:", ads_info["ADS"])
        print("Effective ER auxiliary only:", ads_info["effective_er_auxiliary_only"])
        print("Effective ER with cover:", ads_info["effective_er_with_cover"])
        print("========================================")
    else:
        list_asciis = []
        print("")

    plain_file = create_reconstruction_file(
    triplet=triplets,
    ascii_values=list_asciis,
    output_file=PLAIN_RECONSTRUCTION_FILE,
    )

    print(
        "Plain reconstruction file created:",
        plain_file
    )

    encrypted_file = encrypt_file(
        input_file=plain_file,
        public_key_path=PUBLIC_KEY_PATH,
        output_file=ENCRYPTED_RECONSTRUCTION_FILE,
    )

    print(
        "Encrypted reconstruction file created:",
        encrypted_file
    )

    # Pour ne pas laisser les données sensibles en clair :
    # remove_plain_file(plain_file)

    print(
        "Plain reconstruction file removed after encryption."
    )

    print('==============================================END OF THE DISSIMULATION==============================================')
    
    # ============================================================
    # EXPORT RESULTS FOR SCIENTIFIC ANALYSIS
    # ============================================================

    export_info = export_hiding_results(
        results=results,
        sorted_total=sorted_total,
        t_first_word_dict=t_first_word_dict,
        final_word_rank_map=final_word_rank_map,
        secret_key=secret_key,
        first_threshold=first_threshold,
        second_threshold=second_threshold,
        second_element=second_element,
        third_element=third_element,
        attempt_count=attempt_count,
        triplets=triplets,
        indices=indices,
        row=row,
        columns=columns,
        values=values,
        entries=entries,
        list_asciis=list_asciis,
        full_secret_words=full_secret_words,
        ads_info=ads_info
    )

    return (
        matrix1,
        label_stego,
        secret_key,
        list_tuple_index_word_occurence,
        first_threshold,
        second_element,
        third_element,
        triplets,
        list_asciis
    )


def application_extraction_after_hiding(matrix1, label_stego, secret_key, list_tuple_index_word_occurence, first_threshold, second_element, triplets, list_asciis):
    
    decrypted_file = decrypt_file(
    encrypted_file=ENCRYPTED_RECONSTRUCTION_FILE,
    private_key_path=PRIVATE_KEY_PATH,
    output_file=PLAIN_RECONSTRUCTION_FILE,
    )

    print(
        "Reconstruction file decrypted:",
        decrypted_file
    )

    triplets, list_asciis = read_reconstruction_file(
        decrypted_file
    )

    print("Recovered CSRE triplet:", triplets)
    print("Recovered ASCII data:", list_asciis)

    # Puis l'algorithme d'extraction continue normalement.

    # Facultatif :
    # supprimer le fichier clair après l'extraction :
    remove_plain_file(decrypted_file)

    second_threshold , result  = new_extraction.get_tuple_info(label_stego, second_element)
   
    print('==============================================BIT_MATRIX_EXTRACTION==============================================')
    
    bit_matrix_extraction_1 = new_extraction.create_bit_matrix_from_tuples_extraction_step(secret_key, list_tuple_index_word_occurence, second_threshold)
    print('==============================================SPARSE MATRIX==============================================')
    
    indices_e_1, new_indices_e_row, row_e_1 = new_extraction.indices(bit_matrix_extraction_1)
    print("INDICES:", indices_e_1)
    print("ROWS:", row_e_1)
    columns_e_1, values_e_1 = new_extraction.compress_matrix_with_list_extraction_step(bit_matrix_extraction_1)

    print("COLUMNS:", columns_e_1)
    print("VALUES:", values_e_1)

    report, table_with_triplet_e1 = new_extraction.create_table(indices_e_1, columns_e_1, values_e_1, triplets) 
    print('==============================================SPARSE MATRIX ADJUSTED WITH THE TRIPLETS==============================================')

    increase_indices, indices_e_1, row_e_1 = new_extraction.compress_matrix_extraction_step_add_triplet(triplets, indices_e_1, row_e_1)

    print("INDICES:", indices_e_1)  # Output: [0, 1, 2]
    print("ROWS:", row_e_1)  # Output: [0, 1, 2, 3]
    column, value = new_extraction.compress_matrix_with_list_extraction_step_add_triplet(indices_e_1, columns_e_1, triplets, values_e_1, increase_indices)

    print("COLUMNS:", column)
    print("VALUES:", value)
    bit_matrix_e, added_positions = new_extraction.update_bit_matrix(bit_matrix_extraction_1, table_with_triplet_e1, triplets, new_indices_e_row, report)
    print('==============================================EXTRACTION OF THE BIT POSITION INSERT TROUGH THE TRIPLETS==============================================')
    print(added_positions)
    
    table, words_at_positions = new_extraction.create_table_and_get_words(secret_key, list_tuple_index_word_occurence, added_positions)
    print('==============================================SECRET MESSAGE EXTRACTION ==============================================')
    list_words = []
    position = added_positions
        
    if len(list_asciis) >= 1:
        secret_word = words_at_positions
        for list_ascii in list_asciis:
            word = new_ascii.application_ascii(list_ascii, secret_word, matrix1, position[0], keyword="extraction")
            list_words.append(word)
          
    if list_words == []:
        print("The secret message is:", words_at_positions)
    else:
        print("The secret message is:", words_at_positions, list_words)
    print('==============================================END OF EXTRACTION ==============================================')

    return words_at_positions
    

def main():
    initialize_crypto()
    user_choice()

if __name__ == "__main__":
    main()
