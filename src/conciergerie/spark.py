"""Création de la session Spark locale, identique pour tous les notebooks."""

import os
import re
import subprocess
import sys


def _trouver_java():
    # Spark 3.5 a besoin de Java 17 (ou 21) : on cherche une de ces versions installées sur le Mac
    sortie = subprocess.run(["/usr/libexec/java_home", "-V"], capture_output=True, text=True)
    jvms = re.findall(r"^\s*(\d+)[.\s].*?(/\S.*)$", sortie.stdout + sortie.stderr, re.MULTILINE)
    for voulue in ("17", "21"):
        for version, chemin in jvms:
            if version == voulue:
                return chemin.strip()
    raise RuntimeError("Installer Java 17 : brew install openjdk@17")


def creer_session_spark(nom="Datathon - Conciergeries Paris", memoire="8g"):
    os.environ["JAVA_HOME"] = _trouver_java()
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"

    import setuptools  # noqa: F401  (Python 3.12 : fournit distutils, encore utilisé par PySpark 3.5)
    from pyspark.sql import SparkSession

    # Session locale : tous les cœurs du Mac, mémoire driver configurable
    spark = (SparkSession.builder
             .master("local[*]")
             .appName(nom)
             .config("spark.driver.memory", memoire)
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.ui.showConsoleProgress", "false")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark
