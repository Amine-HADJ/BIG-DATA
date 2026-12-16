"""Grille de cellules d'environ 250 m × 250 m, commune à tous les notebooks.

Chaque point (logement, commerce, station, DPE, vente DVF) reçoit le numéro de la cellule
qui le contient. Deux tables se relient alors par une simple égalité sur `cellule_id`,
sans calcul de distance ni produit cartésien.
"""

from pyspark.sql import functions as F

# Taille d'une cellule en degrés : 250 m en latitude, et 250 m en longitude à la latitude
# de Paris (un degré de longitude y mesure environ 73 km, contre 111 km pour la latitude)
PAS_LAT = 0.00225
PAS_LON = 0.0034


def ajouter_cellule(df, lat="latitude", lon="longitude"):
    """Ajoute cel_lat, cel_lon (numéros de ligne et de colonne) et cellule_id ("ligne_colonne")."""
    return (df.withColumn("cel_lat", F.floor(F.col(lat) / PAS_LAT).cast("int"))
              .withColumn("cel_lon", F.floor(F.col(lon) / PAS_LON).cast("int"))
              .withColumn("cellule_id", F.concat_ws("_", F.col("cel_lat").cast("string"),
                                                        F.col("cel_lon").cast("string"))))
