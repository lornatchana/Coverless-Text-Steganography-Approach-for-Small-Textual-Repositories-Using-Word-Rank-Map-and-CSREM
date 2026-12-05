
import sys
import subprocess
import os
import re
from collections import Counter
import math
import string
import numpy as np
#from extraction import *



class Hiding:
    def __init__(self, directory,label_stego):
        
        self.directory = directory
        self.label_stego = label_stego
    
    @staticmethod
    def get_file_encoding(file_path):
        encoding = 'UTF-8'
        with open(file_path, 'r') as file:
            encoding = file.encoding
        return encoding

        
    def list_words_by_occurrences(self):
        results = {}
        total_counter = Counter()

        # Traverse the directory
        for filename in os.listdir(self.directory):
            file_path = os.path.join(self.directory, filename)
            
            # Check if it's a text file
            if os.path.isfile(file_path) and filename.endswith('.txt'):
                try:
                    # Attempt to read the file with UTF-8 encoding
                    encoding = self.get_file_encoding(file_path)
                    #print(f'file {filename} encoding {encoding}')
                    with open(file_path, 'r', encoding=encoding) as f:
                        text = f.read()
                except UnicodeDecodeError:
                    # Handle decoding error with a fallback encoding
                    with open(file_path, 'r', encoding='ISO-8859-1') as f:
                        text = f.read()
                except Exception as e:
                    print(f"Error reading {file_path}: {e}")
                    continue  # Skip to the next file if there's an error

                # Normalize the text: convert to lowercase and split into words
                text = text.lower()
                
                # Remove special characters and punctuation using regex
                words = re.findall(r'\b\w+\b', text)
                
                # Count word occurrences for this file
                counter = Counter(words)
                
                # Update the total counter
                total_counter.update(counter)
                
                # Sort words by decreasing occurrences
                sorted_words = sorted(counter.items(), key=lambda x: x[1], reverse=True)
                
                # Store results in the dictionary
                results[filename] = sorted_words

        # Prepare the summary of all words
        sorted_total = sorted(total_counter.items(), key=lambda x: x[1], reverse=True)

        return results, sorted_total


    def get_secret_and_threshold(self,number_of_word):
        # Ask the user for the secret key T until a valid integer is provided
        while True:
            print('==============================================HIDING INFORMATION ==============================================')
            try:
                secret_key = int(input("Please enter the secret key (T) as an integer: "))
                # Vérifier que secret_key est une racine carrée d'un nombre inférieur ou égal à number_of_word
                if secret_key * secret_key <= number_of_word:
                    break  # Exit the loop if input is valid
                else:
                    print(f"The secret key must be such that its square is less than or equal to {number_of_word}.")
            except ValueError:
                print("Invalid input. Please enter an integer.")

        # Ask the user for the first threshold S2 until a valid integer is provided
        while True:
            try:
                first_threshold = int(input("Please enter the first threshold (S1) as an integer: "))
                break  # Exit the loop if input is valid
            except ValueError:
                print("Invalid input. Please enter an integer.")
        secret_words =[]
        while True:
            try:
                num_words = int(input("How many words do you want to enter? ")) # Ask the user for the number of words

                break  # Exit the loop if input is valid
            except ValueError:
                print("Invalid input. Please enter an integer.")
        for i in range(num_words): # Loop the number of times equal to the number of words
          secret_word = input(f"Enter the secret word {i + 1}: ") # Ask for each word
          secret_word = secret_word.strip().lower()
          secret_words.append(secret_word) # append word to the list

        print("\nThe words you entered are:", secret_words) # print the list
        
        
        """
        secret_words =[]
        while True:
            try:
                number_secret_word = int(input("How many words do you want to dissimulated:"))
                break
            except ValueError:
                print("Enter an integer")

        while True:
            try:
                if number_secret_word != len(secret_words):  
                    words_enter = input("Enter the secret word")
                    words_enter = words_enter.lower()
                    secret_words.append(words_enter)
                    
                else:
                    print("we have recorderd all your secrets words")
                    break
            except ValueError:
                print("Enter your secret words")"""
        return secret_key, first_threshold, secret_words


    def convert_to_bits(self,data, threshold):
        conversion_bit = {}
        
        for key, tuples in data.items():
            bits = []
            for value_tuple in tuples[0]:  # On prend le premier élément de la liste des tuples
                value = value_tuple[1]  # On récupère la deuxième valeur du tuple
                bits.append(1 if value >= threshold else 0)
            conversion_bit[key] = bits
        
        return conversion_bit


    def bit_comparison(self,conversion_bit):
        count_0 = {}
        count_1 = {}
        
        for key, bits in conversion_bit.items():
            num_0 = bits.count(0)
            num_1 = bits.count(1)
            
            if num_0 not in count_0:
                count_0[num_0] = []
            count_0[num_0].append(key)
            
            if num_1 not in count_1:
                count_1[num_1] = []
            count_1[num_1].append(key)

        return count_0, count_1


    def find_best_group(self,count_0, min_zeros=1):
        best_group = []
        max_keys_count = 0
        
        for num_0, keys in count_0.items():
            if num_0 >= min_zeros:  # On vérifie le seuil de 0
                if len(keys) > max_keys_count:
                    max_keys_count = len(keys)
                    best_group = keys
        
        return best_group

    def bit_numbers(self,s):
        return len(s) * 8  # Chaque caractère est codé sur 8 bits

    def create_label_stego(self,best_group, t_first_word_dict):
        self.label_stego = {}
        new_label = 1
        for key, (word, _) in t_first_word_dict.items():
            if word in best_group:
                rank_global_rank_map_and_new_rank=(key,new_label)
                self.label_stego[rank_global_rank_map_and_new_rank] = word
                new_label +=1
        return self.label_stego


    def objet_stego_possible(self,label_stego, final_word_rank_map):
        objet_stego_possibilities = {}

        # Iterate through key-value pairs of label_stego
        for rank_global_rank_map_and_new_rank, word in self.label_stego.items():
            # Check if the word exists in final_word_rank_map
            if word in final_word_rank_map:
                # Create a tuple with the word and its corresponding rank mapping
                word_rank_tuple = (word, rank_global_rank_map_and_new_rank)
                # Store the result in objet_stego_possibilities
                objet_stego_possibilities[word_rank_tuple] = final_word_rank_map[word]
        
        return objet_stego_possibilities

    def objet_stego_choice(self,objet_stego_possibilities):
        final_objet_stego = {}
        final_objet_stego_choice = {}
        # Iterate over the dictionary elements
        for (word, (global_rank, new_rank)), value in objet_stego_possibilities.items():
            # Initialize an empty list to store valid tuples
            valid_tuples = []

            # Iterate through the tuples in the value list
            for file_tuple in value[0]:  # Unpack the inner list
                if file_tuple[0] == global_rank:
                    # If the first element matches the global rank, keep the tuple
                    valid_tuples.append(file_tuple)
                    final_objet_stego_choice[(word, (global_rank, new_rank))] = valid_tuples
                else:
                    # If it doesn't match, add a placeholder tuple (0, 0, 0)
                    valid_tuples.append((0, 0, 0))

            # Store the result in the final dictionary
            final_objet_stego[(word, (global_rank, new_rank))] = valid_tuples
            """ 
            METTRE UN CODE POUR ARRETER LE PROGRAMME EN CAS DE NON DECOUVERTE D'OBJET STEGO   

            if all(value == 0 for value in final_objet_stego.values()):
                print("Pas d'objet trouvé")

            """
        return final_objet_stego,final_objet_stego_choice


    def getting_second_threshold(self,final_objet_stego_choice):
        
        list_possible_threshold = []
        for (word, (global_rank, new_rank)), value in final_objet_stego_choice.items():
            list_possible_threshold.append(new_rank)
        
        second_threshold = list_possible_threshold[0]

        return second_threshold


        
    def create_word_matrix_from_tuples(self,secret_key, tuple_list):
        # Sort tuple list by ascending index to guarantee order
        sorted_tuples = sorted(tuple_list, key=lambda x: x[0])

        # Extract words from sorted tuples
        words = [tup[1] for tup in sorted_tuples]
        size_array = secret_key * secret_key

        # Complete the list if it contains less than `size_array` words
        while len(words) < size_array:
            words.append(" ")

        # Find the maximum word length for alignment
        max_word_length = max(len(word) for word in words)

        # Convert the list into a matrix of size `secret_key` x `secret_key`.
        matrix = [words[i * secret_key:(i + 1) * secret_key] for i in range(secret_key)]

        # Display table with indices
        print("      " + "  ".join(f"{j:^{max_word_length}}" for j in range(secret_key)))
        print("   " + "-" * (max_word_length * secret_key + secret_key * 2 - 1))

        for i, row in enumerate(matrix):
            formatted_row = "  ".join(word.center(max_word_length) for word in row)
            print(f"{i:2} | {formatted_row}")

        return matrix



    def get_word(self,matrix, row, col, secret_key):
        """Retrieves a word or bit of words from the table using clues (row, column)."""
        value_secret = secret_key-1
        if 0 <= row < secret_key and 0 <= col < secret_key:
            return matrix[row][col]
        else:
            raise IndexError("Les indices doivent être entre 0 et {value_secret}.")

    #start from a word we can get the position of this word in the matrix. Example: positions= {'go': (3, 2)}
    """    def get_positions(self,matrix, selected_words):
        #Finds the (row, col) positions of all selected words in the matrix.
        positions = []
        for row in range(len(matrix)):
            for col in range(len(matrix[row])):
                if matrix[row][col] in selected_words:
                    positions.append((row, col))  # Collect positions as (row, col) tuples
                    sys.exit()
        return positions
    """
    
    """def get_positions(self, matrix, selected_words):
    
        #Finds the (row, col) position of the first occurrence of any selected word in the matrix
        #and stops immediately after finding it.
        
        for row in range(len(matrix)):
            for col in range(len(matrix[row])):
                if matrix[row][col] in selected_words:
                    positions=[(row, col)]
        return positions  # Return immediately with the position as a list
        """

    def get_positions(self, matrix, selected_word):
        """
        Trouve la position (row, col) de la première occurrence exacte du mot.

        La recherche est normalisée avec strip().lower() pour éviter qu'un
        espace invisible ou une différence de casse fasse échouer une recherche
        alors que le mot est visuellement présent dans la matrice.
        """
        if not matrix or selected_word is None:
            return None

        target = str(selected_word).strip().lower()

        if not target:
            return None

        for row in range(len(matrix)):
            for col in range(len(matrix[row])):
                cell = matrix[row][col]

                if cell is None:
                    continue

                normalized_cell = str(cell).strip().lower()

                if normalized_cell == target:
                    print(
                        f"DEBUG get_positions: word={target!r} "
                        f"found at (row={row}, col={col})"
                    )
                    return [(row, col)]

        # Diagnostic utile si la recherche échoue.
        print(f"DEBUG get_positions: word {target!r} NOT FOUND")
        return None


    """  # IT WILL ALLOW US TO GET A SPARSE MATRIX
    def create_bit_matrix_from_tuples(self,secret_key, tuple_list, threshold, selected_words):
        # Trier la liste de tuples par index croissant pour garantir l'ordre
        print("tuple_list",tuple_list)
        sorted_tuples = sorted(tuple_list, key=lambda x: x[0])
        
        # Extraire les occurrences et appliquer les règles de transformation
        occurrences = [
            1 if tup[1] in selected_words or tup[2] >= threshold else 0
            for tup in sorted_tuples
        ]

        

        size_array = secret_key * secret_key

        # Compléter la liste si elle contient moins de `size_array` éléments
        while len(occurrences) < size_array:
            occurrences.append(0)
        
        # Convertir la liste en une matrice de taille `secret_key` x `secret_key`
        bit_matrix = [occurrences[i * secret_key:(i + 1) * secret_key] for i in range(secret_key)]

        # Afficher le tableau avec les indices
        print("      " + "  ".join(f"{j:2}" for j in range(secret_key)))
        print("   " + "-" * (3 * secret_key + secret_key*2 - 1))

        for i, row in enumerate(bit_matrix):
            formatted_row = "  ".join(f"{val:^3}" for val in row)
            print(f"{i:2} | {formatted_row}")

        return bit_matrix"""

    def create_bit_matrix_from_tuples(self, secret_key, tuple_list, threshold, selected_words):
        """
        Construit la Bit Matrix utilisée pendant la dissimulation.

        selected_words peut être une chaîne (cas courant: premier mot secret)
        ou une collection de mots. On la normalise explicitement afin d'éviter
        le test ambigu `word in selected_words` lorsqu'il s'agit d'une chaîne.

        Exemple du bug:
            selected_words = "this"
            word = "is"

        En Python, "is" in "this" vaut True. Cela forçait à tort le bit de
        "is" à 1 et pouvait produire une Bit Matrix différente de celle
        reconstruite par le récepteur.
        """
        sorted_tuples = sorted(tuple_list, key=lambda x: x[0])

        if isinstance(selected_words, str):
            selected_word_set = {selected_words}
        else:
            selected_word_set = set(selected_words or [])

        occurrences = []
        counted_words = set()

        for tup in sorted_tuples:
            word = tup[1]

            force_message_bit = word in selected_word_set
            threshold_bit = tup[2] >= threshold

            if force_message_bit or threshold_bit:
                if word not in counted_words:
                    occurrences.append(1)
                    counted_words.add(word)
                else:
                    occurrences.append(0)
            else:
                occurrences.append(0)

        size_array = secret_key * secret_key

        while len(occurrences) < size_array:
            occurrences.append(0)

        occurrences = occurrences[:size_array]

        bit_matrix = [
            occurrences[i * secret_key:(i + 1) * secret_key]
            for i in range(secret_key)
        ]

        print("      " + "  ".join(f"{j:2}" for j in range(secret_key)))
        print("   " + "-" * (3 * secret_key + secret_key * 2 - 1))

        for i, row in enumerate(bit_matrix):
            formatted_row = "  ".join(f"{val:^3}" for val in row)
            print(f"{i:2} | {formatted_row}")

        return bit_matrix

    # IT WILL ALLOW US TO GET in CONSIDERATION MORE ZERO IN THE  SPARSE MATRIX

    def count_zeros_from_positions(self,bit_matrix, word_positions):
        """Counts consecutive zeros to the left and above for each word position and returns their coordinates."""
        total_zero_line = 0
        total_zero_column = 0

        zero_line_coords = []   # Store coordinates of zeros on the left
        zero_column_coords = [] # Store coordinates of zeros above

        # Iterate over all (row, col) positions
        for (row_position, col_position) in word_positions:
            row_position, col_position = int(row_position), int(col_position)  # Ensure row and col are integers

            # Count consecutive zeros to the left in the same row
            zero_line = 0
            for j in range(col_position - 1, -1, -1):  # Move leftwards in the row
                if bit_matrix[row_position][j] == 0:
                    zero_line += 1
                    zero_line_coords.append((row_position, j))  # Save the coordinate of this zero
                else:
                    break
            total_zero_line += zero_line  # Accumulate total zeros on the line

            # Count consecutive zeros above in the same column
            zero_column = 0
            for i in range(row_position- 1, -1, -1):  # Move upwards in the column
                if bit_matrix[i][col_position] == 0:
                    zero_column += 1
                    zero_column_coords.append((i, col_position))  # Save the coordinate of this zero
                else:
                    break
            total_zero_column += zero_column  # Accumulate total zeros in the column

        # Return the total counts and the coordinates of all zeros found
        return total_zero_line, total_zero_column, zero_line_coords, zero_column_coords,row_position, col_position
        


    """def compress_matrix(self,matrix, total_zero_column):
        indices = []
        row = []  # This will contain the starting index for each row in the compressed matrix

        current_index = 0  # Track the current position in the indices list

        # Traverse the matrix row by row
        for r in matrix:
            # Add the starting index of the current row to 'row'
            row.append(current_index)

            # Add indices for non-zero values only
            for val in r:
                if val != 0:
                    indices.append(current_index)
                    current_index += 1
        row_current=current_index
        # Add additional zero columns only if total_zero_column > 0
        if total_zero_column > 0:
            for _ in range(total_zero_column):
                indices.append(current_index)
                current_index += 1
        
        # Add the final row index after processing all rows
        row.append(row_current)

        # Ensure 'row' has the same length as 'indices' by truncating it if needed
        if len(row) > len(indices):
            row = row[:len(indices)]

        return indices, row"""

    def compress_matrix_with_list(self,matrix, list_c):
        columns = []
        values = []

        # Create a set from list_c for faster lookups
        list_c_set = set(list_c)

        # Traverse the matrix row by row
        for i, row in enumerate(matrix):
            for j, val in enumerate(row):
                # Check if the current element is non-zero or in list_c
                if val != 0 or (i, j) in list_c_set:
                    columns.append(j)  # Store the column index
                    values.append(int(val))  # Convert to plain int

        return columns, values
    
    def compress_matrix(self, matrix, total_zero_column):
        indices = []
        row = []  # This will contain the starting index for each row in the compressed matrix
        positions = []  # To store (row_position, col_position) of non-zero elements

        current_index = 0  # Track the current position in the indices list

        # Traverse the matrix row by row
        for r_idx, r in enumerate(matrix):
            # Add the starting index of the current row to 'row'
            row.append(current_index)

            # Add indices for non-zero values only
            for c_idx, val in enumerate(r):
                if val != 0:
                    indices.append(current_index)
                    positions.append((r_idx, c_idx))  # Store the position (row, column)
                    current_index += 1

        row_current = current_index
        # Add additional zero columns only if total_zero_column > 0
        if total_zero_column > 0:
            for _ in range(total_zero_column):
                indices.append(current_index)
                current_index += 1

        # Add the final row index after processing all rows
        row.append(row_current)

        # Ensure 'row' has the same length as 'indices' by truncating it if needed
        if len(row) > len(indices):
            row = row[:len(indices)]

        return indices, row, positions


    def find_index_of_bit(self,matrix, row_position, col_position):
        """
        Trouve l'indice correspondant à l'élément à la position (row_position, col_position)
        dans une matrice compressée.

        Arguments:
            matrix: La matrice originale.
            row: La liste des départ d’indices par ligne.
            indices: La liste compressée contenant les indices des valeurs non nulles.
            row_position: La position de la ligne de l'élément à trouver.
            col_position: La position de la colonne de l'élément à trouver.

        Retourne:
            L'indice de l'élément non nul dans le tableau compressé indices.
        """
        if not (0 <= row_position < len(matrix)) or not (0 <= col_position < len(matrix[0])):
            raise ValueError("The specified position is out of bounds.")

        # Check if the bit at the position is non-zero
        if matrix[row_position][col_position] == 0:
            return None  # The bit is zero, so it's not in the compressed array

        # Calculate the index in the compressed array
        index = 0
        for r in range(len(matrix)):
            for c in range(len(matrix[r])):
                if matrix[r][c] != 0:
                    if r == row_position and c == col_position:
                        return index
                    index += 1

        return None  # In case something goes wrong



    #Get the value at a specific column
    def get_unique_column_value(self,matrix, column_number):
        """
        Retrieves the unique value present in the specified column.
        If multiple distinct values are found, it returns None.
        """
        unique_values = set()  # Use a set to store unique values

        # Traverse each row to extract the value at the given column number
        for row in matrix:
            if column_number < len(row):  # Ensure the column is within bounds
                val = row[column_number]
                if val != 0:  # Ignore zero values (if needed)
                    unique_values.add(val)

        # Check if there's exactly one unique non-zero value
        if len(unique_values) == 1:
            return unique_values.pop()  # Return the unique value
        else:
            return None  # Return None if there are multiple or no unique values
    
    def table_to_getting_triplets(self,indices,columns, values):
        # Empiler les trois listes pour former un tableau de 3 lignes
        table_triplets = np.array([indices,columns, values])
        return table_triplets

    def build_csre_from_bit_matrix(self, bit_matrix, reference_position):
       

        ref_row, ref_col = reference_position

        matrix = [row[:] for row in bit_matrix]
        matrix[ref_row][ref_col] = 1

        indices = []
        row_ptr = []
        columns = []
        values = []
        entries = []

        current_index = 0

        for i, row in enumerate(matrix):
            row_ptr.append(current_index)

            for j, val in enumerate(row):
                keep_non_zero = val != 0
                keep_structural_zero = (j == ref_col and i < ref_row and val == 0)

                if keep_non_zero or keep_structural_zero:
                    indices.append(current_index)
                    columns.append(j)
                    values.append(int(val))
                    entries.append((current_index, i, j, int(val)))
                    current_index += 1

        row_ptr.append(current_index)

        return indices, row_ptr, columns, values, entries
