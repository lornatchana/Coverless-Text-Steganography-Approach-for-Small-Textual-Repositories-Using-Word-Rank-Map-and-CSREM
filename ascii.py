class Ascii_transform:
    def __init__(self, situation="ok"):
        self.situation = situation

    def get_coordinates_from_user(self, secret_words, matrix):
        """
        secret_words peut être soit:
        - une string (un seul mot)
        - une liste de mots [w1, w2, ...]

        On renvoie une liste de coordonnées absolues [(row, col), ...]
        dans l'ordre des mots fournis.
        """
        coordinates = []

        # uniformiser en liste
        if isinstance(secret_words, str):
            words_to_find = [secret_words]
        else:
            words_to_find = list(secret_words)

        for word in words_to_find:
            found = False
            for i, row in enumerate(matrix):
                if word in row:
                    j = row.index(word)
                    coordinates.append((i, j))
                    found = True
                    break
            if not found:
                raise ValueError(f"Word '{word}' not found in the matrix.")
        return coordinates

    def shift_coordinates(self, coordinates, origin):
        """
        Convertit des indices de matrice (row, col) vers les coordonnées
        cartésiennes relatives (x, y) du repère (O, i, j).

        Dans la matrice Python :
            - row augmente vers le bas
            - col augmente vers la droite

        Dans le repère de l'article :
            - x augmente vers la droite (axe i)
            - y augmente vers le haut  (axe j)

        Donc, pour une origine (origin_row, origin_col) et une cible
        (target_row, target_col) :

            x_rel = target_col - origin_col
            y_rel = origin_row - target_row

        Exemple : origine (1, 7), cible "tell" (2, 4)
            -> x = 4 - 7 = -3
            -> y = 1 - 2 = -1
            -> (-3, -1)
        """
        origin_row, origin_col = self._normalize_coordinate(origin, "origin")

        relative_coordinates = []
        for target_row, target_col in coordinates:
            x_rel = target_col - origin_col
            y_rel = origin_row - target_row
            relative_coordinates.append((x_rel, y_rel))

        return relative_coordinates

    def encode_to_ascii(self, coords):
        """
        coords : liste de coordonnées relatives [(x_rel,y_rel), ...]

        Étapes:
         1. sérialiser en "x y;x y;..."
            ex: [(0,1), (2,-3)] -> "0 1;2 -3"
         2. convertir chaque caractère en son code ASCII -> "48 32 49 ..."

        Retour: string d'entiers ASCII séparés par espaces.
        """
        plaintext = ";".join(f"{x} {y}" for (x, y) in coords)
        ascii_result = " ".join(str(ord(c)) for c in plaintext)
        return ascii_result

    def decode_from_ascii(self, ascii_str):
        """
        ascii_str : string contenant des entiers ASCII séparés par espaces.
        Fait l'inverse de encode_to_ascii.

        Étapes:
         1. "48 32 49 ..." -> "0 1;2 -3"
         2. split(";") -> ["0 1", "2 -3"]
         3. chaque morceau -> (x,y) en int

        Retour: liste coords relatives [(x_rel,y_rel), ...]
        """
        decoded_text = "".join(chr(int(code)) for code in ascii_str.split())
        # exemple decoded_text = "0 1;2 -3"

        parts = decoded_text.split(";") if decoded_text else []

        coords = []
        for part in parts:
            p = part.strip()
            if not p:
                continue
            xy = p.split()
            if len(xy) != 2:
                raise ValueError(f"Invalid coordinate chunk '{part}' in decoded text '{decoded_text}'")
            x = int(xy[0])
            y = int(xy[1])
            coords.append((x, y))
        return coords

    def find_words_from_coordinates(self, coords, origin, matrix):
        """
        Opération inverse de shift_coordinates().

        Les coordonnées reçues sont cartésiennes (x_rel, y_rel).
        On reconstruit les indices de matrice ainsi :

            target_col = origin_col + x_rel
            target_row = origin_row - y_rel
        """
        origin_row, origin_col = self._normalize_coordinate(origin, "origin")

        print("Origin matrix coordinate (row, col):", (origin_row, origin_col))
        print("Matrix size:", len(matrix), "rows")

        absolute_coords = []
        for x_rel, y_rel in coords:
            target_col = origin_col + x_rel
            target_row = origin_row - y_rel

            print(
                f"Cartesian relative ({x_rel},{y_rel}) "
                f"-> matrix absolute ({target_row},{target_col})"
            )
            absolute_coords.append((target_row, target_col))

        words = []
        for row, col in absolute_coords:
            if 0 <= row < len(matrix) and 0 <= col < len(matrix[row]):
                words.append(matrix[row][col])
            else:
                raise IndexError(
                    f"Matrix coordinate ({row},{col}) is out of bounds. "
                    f"Origin={(origin_row, origin_col)}, matrix rows={len(matrix)}."
                )

        return words

    def _normalize_coordinate(self, coordinate, name="coordinate"):
        """Normalise une coordonnée en tuple (row, col)."""
        if (
            isinstance(coordinate, (list, tuple))
            and len(coordinate) == 1
            and isinstance(coordinate[0], (list, tuple))
        ):
            coordinate = coordinate[0]

        if not isinstance(coordinate, (list, tuple)) or len(coordinate) != 2:
            raise ValueError(
                f"{name} must be a coordinate (row, col), got: {coordinate!r}"
            )

        return (int(coordinate[0]), int(coordinate[1]))

    def application_ascii(
        self,
        list_ascii,
        secret_words,
        matrix,
        position,
        keyword="hiding",
        target_position=None
    ):
        """
        Conversion des coordonnées relatives en ASCII et opération inverse.

        keyword == "hiding":
            - position = coordonnée absolue du PREMIER mot secret (origine)
            - target_position = coordonnée absolue du mot courant, calculée
              par main.py avec la même logique que pour le mot de référence
            - secret_words n'est conservé que pour l'affichage / compatibilité
            - retourne une chaîne ASCII représentant UNE coordonnée relative

        keyword == "extraction":
            - list_ascii = chaîne ASCII reçue
            - position = coordonnée absolue reconstruite du premier mot secret
            - reconstruit (row, col) à partir des coordonnées cartésiennes
              relatives puis retourne le mot situé à cette position

        Important:
            ascii.py ne recherche plus lui-même la position du mot pendant
            la dissimulation. Cela évite de choisir une occurrence différente
            de celle déterminée par le flux principal.
        """

        origin = self._normalize_coordinate(position, "origin")

        if keyword == "hiding":
            if target_position is None:
                raise ValueError(
                    "target_position is required in hiding mode. "
                    "The absolute coordinate must be supplied by main.py."
                )

            target = self._normalize_coordinate(
                target_position,
                "target_position"
            )

            abs_coords = [target]
            rel_coords = self.shift_coordinates(abs_coords, origin)

            print("Reference/origin coordinate:", origin)
            print("Target absolute coordinate:", target)
            print("Relative coordinate:", rel_coords[0])

            return self.encode_to_ascii(rel_coords)

        elif keyword == "extraction":
            rel_coords = self.decode_from_ascii(list_ascii)
            words = self.find_words_from_coordinates(
                rel_coords,
                origin,
                matrix
            )
            return words

        else:
            raise ValueError("Invalid keyword. Use 'hiding' or 'extraction'.")


#ascii_transform(matrix, ref_point,"bye")
