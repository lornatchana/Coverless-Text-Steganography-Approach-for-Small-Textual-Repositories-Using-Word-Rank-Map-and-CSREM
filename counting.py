import os
import shutil

def rename_and_copy_txt_files(input_dir, output_dir, start_number=0):
    # Vérifie que le dossier d'entrée existe
    if not os.path.isdir(input_dir):
        print(f"Erreur : le dossier d'entrée '{input_dir}' n'existe pas.")
        return

    # Crée le dossier de sortie s'il n'existe pas
    os.makedirs(output_dir, exist_ok=True)

    # Récupère tous les fichiers .txt dans le dossier d'entrée
    txt_files = [f for f in os.listdir(input_dir) if f.lower().endswith('.txt')]

    # Trie les fichiers pour un ordre déterministe (facultatif)
    txt_files.sort()

    # Boucle pour renommer et copier chaque fichier
    for i, filename in enumerate(txt_files):
        old_path = os.path.join(input_dir, filename)
        new_name = f"{start_number + i}.txt"
        new_path = os.path.join(output_dir, new_name)

        shutil.copy2(old_path, new_path)  # copy2 preserve metadata
        print(f"Copié et renommé : {filename} -> {new_name}")

# Utilisation
input_directory = "pos"
output_directory = "mix"

rename_and_copy_txt_files(input_directory, output_directory, start_number=12500)