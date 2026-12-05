
import os
import numpy as np


class Extraction:
    def __init__(self, directory,label_stego):
        
        self.directory = directory
        self.label_stego = label_stego
        
        
    def get_tuple_info(self,label_stego, second_element):
 
        for key, value in label_stego.items():
            if key[0] == second_element:
                second_threshold  = key[1]
                final_objet_stego_choice =value
                print("the second_threshold and final_objet_stego_choice")
                return second_threshold , final_objet_stego_choice 
        return None, None  # Return (None, None) if no matching key is found

    

    #creation of a bit matrix
    def create_bit_matrix_from_tuples_extraction_step(self,secret_key, list_tuple_index_word_occurence, first_threshold):
        
        # sort the list of tuple in croissant order of index
        sorted_tuples = sorted(list_tuple_index_word_occurence, key=lambda x: x[0])
        # determination of the array size 
        size_array = secret_key * secret_key
        occurrences = [
            1 if tup[2] >= first_threshold else 0
            for tup in sorted_tuples
        ]
        # Compléter la liste si elle contient moins de `size_array` éléments
        while len(occurrences) < size_array:
            occurrences.append(0)
        
        # Convertir la liste en une matrice de taille `secret_key` x `secret_key`
        bit_matrix_e = [occurrences[i * secret_key:(i + 1) * secret_key] for i in range(secret_key)]

        # Afficher le tableau avec les indices
        print("      " + "  ".join(f"{j:2}" for j in range(secret_key)))
        print("   " + "-" * (3 * secret_key + secret_key*2 - 1))

        for i, row in enumerate(bit_matrix_e):
            formatted_row = "  ".join(f"{val:^3}" for val in row)
            print(f"{i:2} | {formatted_row}")
        # we have at the end a bit matrix according to the second threshold
        return bit_matrix_e


    #transformation in a CSR matrix

    def compress_matrix_extraction_step(self,bit_matrix_e):
        bit_matrix_extraction_1 = np.array(bit_matrix_e)
        indices_e_1 = []
        row_e_1 = []  # This will contain the starting index for each row in the compressed matrix

        current_index = 0  # Track the current position in the indices list

        # Traverse the matrix row by row
        for r in bit_matrix_extraction_1:
            # Add the starting index of the current row to 'row'
            row_e_1.append(current_index)

            # Add indices for non-zero values only
            for val in r:
                if val != 0:
                    indices_e_1.append(current_index)
                    current_index += 1
        row_current=current_index
        
        # Add the final row index after processing all rows
        row_e_1.append(row_current)

        # Ensure 'row' has the same length as 'indices' by truncating it if needed
        if len(row_e_1) > len(indices_e_1):
            row_e_1 = row_e_1[:len(indices_e_1)]

        return indices_e_1, row_e_1

    
    def indices(self, bit_matrix_e):
        #we created to have indices under tuple form the first tuple is the line number and the second one indices

        bit_matrix_extraction_1 = np.array(bit_matrix_e)
        indices_e_1 = []  # Original list of indices
        new_indices_e_1 = []  # List to store tuples (line, index)
        row_e_1 = []  # List to store the starting index of each row (non-zero elements)

        current_index = 0  # Tracks the current position in the non-zero indices list

        # Traverse the matrix line by line
        for line_idx, line in enumerate(bit_matrix_extraction_1):
            # Add the starting index of the current row (non-zero elements) to 'row_e_1'
            row_e_1.append(current_index)

            # Traverse elements in the current line
            for col_idx, val in enumerate(line):
                if val != 0:  # Only consider non-zero elements
                    indices_e_1.append(current_index)
                    new_indices_e_1.append((line_idx, current_index))
                    current_index += 1

        # Add the final row index after processing all rows
        row_e_1.append(current_index)

        return indices_e_1, new_indices_e_1, row_e_1

    def compress_matrix_with_list_extraction_step(self,bit_matrix_e):
        columns_e_1 = []
        values_e_1 = []

        # Traverse the matrix row by row
        for i, row in enumerate(bit_matrix_e):
            for j, val in enumerate(row):
                # Check if the current element is non-zero or in list_c
                if val != 0 :
                    columns_e_1.append(j)  # Store the column index
                    values_e_1.append(int(val))  # Convert to plain int

        return columns_e_1, values_e_1

    #create  a table to identify if the triplets is inside the array or not if it's not inside it will add it
    def create_table(self,indices, columns, values,triplets):
        x=triplets[0]
        y=triplets[1]
        t=triplets[2]
        report = None
        # Create the table as a list of lists
        table = [list(indices), list(columns), list(values)]

        # Check if x is in the first row of the table
        if x in table[0]:
            print("element already inside the matrix")
            report="ok"
            return report, table

        # If x is not in the first row, modify the table
        current_max = table[0][-1]  # Last element of the first row

        # Check if the length of indices is less than x
        if len(table[0]) - 1 < x:
            num_new_elements = x - current_max

            # Extend the first row
            new_indices = list(range(current_max + 1, current_max + 1 + num_new_elements))
            table[0].extend(new_indices)

            # Extend the second row by adding `y` first, then duplicating it
            table[1].append(y)
            new_columns = [y] * (num_new_elements - 1)
            table[1].extend(new_columns)

            # Extend the third row with zeros, ensuring the last added element is `t`
            new_values = [0] * (num_new_elements - 1) + [t]
            table[2].extend(new_values)
            

        return report,table


    def compress_matrix_extraction_step_add_triplet(self,triplets, indices, Row):
        increase = triplets[0]
        print("indices:", indices)
        print("increase", increase)
        print("indices[-1]", indices[-1])
        # Cas 1: increase > indices[-1]
        if increase > indices[-1]:
            print("increase is superior")
            # Compléter la liste indices
            for i in range(indices[-1] + 1, increase + 1):
                indices.append(i)
            
            # Compléter la liste Row
            last_value = Row[-1]
            while len(Row) < len(indices):
                Row.append(last_value)
            
            return increase, indices, Row

        # Cas 2: increase < indices[-1]
        elif increase < indices[-1]:
            print("increase is inferior")
            # Trouver l'indice correspondant
            index_position = indices.index(increase)
            return None, indices, Row
            #return None, [indices[index_position]], [Row[index_position]]

        # Cas 3: increase == indices[-1]
        else:  # increase == indices[-1]
            print("increase is egal")
           
            return None, [indices[0]], [Row[0]]

   

            
    def compress_matrix_with_list_extraction_step_add_triplet(self,indices_e_1,columns_e_1, triplets,values_e_1,increase_indices):
        print("test1")
        rank_column = triplets[1] 
        #print('rank_column', rank_column)
        for column in columns_e_1:
            print("test2")
            if rank_column==column:
                #while column < indices_e_1[-1]:
                print("test4")
                print("the second tuple element is in the column list")
                new_column=columns_e_1[column]
                if increase_indices == indices_e_1[-1]:
                    print("test5 ")
                    # print("len(indices_e_1)",len(indices_e_1))
                    while len(indices_e_1) > len(columns_e_1):
                        #new_value = columns_e_1[-1]+1
                        columns_e_1.append(rank_column )
                        zero = 0
                        values_e_1.append(zero)
                    if len(indices_e_1) == len(columns_e_1):
                        print("test6 ")
                        values_e_1[-1] =1
                return columns_e_1, values_e_1

            if rank_column>column:
                print("the rank_column is greater than the list.Then we have to add it in the list and make sure that ")
                print("len(indices_e_1)",len(indices_e_1))
                while len(indices_e_1) > len(columns_e_1):
                    #new_value = columns_e_1[-1]+1
                    columns_e_1.append(rank_column )
                    zero = 0
                    values_e_1.append(zero)
                if len(indices_e_1) == len(columns_e_1):
                    values_e_1[-1] =1
            return columns_e_1, values_e_1
            print("test3")   
            
       

    def update_bit_matrix(self, bit_matrix, table, triplets, indices_e_row=None, report=None):
        """
        Version corrigée.

        Le triplet reste au format :
            (index_csre, column, value)

        La position réelle du premier mot secret est retrouvée en reconstruisant
        la CSRE Matrix de manière déterministe.
        """

        reference_row, reference_col = self.recover_reference_position_from_csre_triplet(
            bit_matrix,
            triplets
        )

        reference_value = triplets[2]

        bit_matrix[reference_row][reference_col] = reference_value

        added_positions = [(reference_row, reference_col)]

        print("Recovered reference position from CSRE triplet:", added_positions)

        return bit_matrix, added_positions


    def create_table_and_get_words(self,secret_key,list_tuple_index_word_occurence, added_positions):
        # Créer un tableau 5x5 avec les mots à partir de la liste
        table = [[None for _ in range(secret_key)] for _ in range(secret_key)]
        
        # Remplir le tableau avec les mots de list_occurence
        for i, (_, word, _) in enumerate(list_tuple_index_word_occurence):
            row, col = divmod(i, secret_key)
            if row < secret_key:
                table[row][col] = word

        # Récupérer les mots aux positions spécifiées
        words_at_positions = [table[row][col] for row, col in added_positions if row < secret_key and col <secret_key]
        
        return table, words_at_positions

    def recover_reference_position_from_csre_triplet(self, bit_matrix, triplets):
       

        target_index, target_col, target_value = triplets

        n_rows = len(bit_matrix)

        candidates = []

        for candidate_row in range(n_rows):
            matrix = [row[:] for row in bit_matrix]

            if not (0 <= target_col < len(matrix[candidate_row])):
                continue

            matrix[candidate_row][target_col] = target_value

            entries = []
            current_index = 0

            for i, row in enumerate(matrix):
                for j, val in enumerate(row):
                    keep_non_zero = val != 0
                    keep_structural_zero = (j == target_col and i < candidate_row and val == 0)

                    if keep_non_zero or keep_structural_zero:
                        entries.append((current_index, i, j, int(val)))
                        current_index += 1

            if target_index < len(entries):
                idx, row, col, val = entries[target_index]

                if idx == target_index and col == target_col and val == target_value:
                    candidates.append((row, col))

        if not candidates:
            base_non_zero = sum(
                1
                for row in bit_matrix
                for value in row
                if value != 0
            )

            raise ValueError(
                "No reference position could be recovered from CSRE triplet "
                f"{triplets}. Initial non-zero count={base_non_zero}. "
                "This usually means that the sender and receiver did not build "
                "the same base Bit Matrix before inserting the message bit."
            )

        unique_candidates = list(dict.fromkeys(candidates))

        if len(unique_candidates) > 1:
            raise ValueError(
                f"Ambiguous CSRE triplet {triplets}. Possible positions: {unique_candidates}"
            )

        return unique_candidates[0]


