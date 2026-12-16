"""Création de la session Spark locale, identique pour tous les notebooks.

Sur Mac, Java est trouvé avec /usr/libexec/java_home (comportement d'origine, inchangé).
Sous Windows, Java est cherché dans les dossiers d'installation habituels et Hadoop
(winutils.exe, hadoop.dll) est déclaré, sans quoi Spark ne peut pas écrire de Parquet.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

# Versions de Java acceptées par Spark 3.5, par ordre de préférence
VERSIONS_JAVA = ("17", "21")

# Windows : dossiers où les installateurs de JDK placent Java
DOSSIERS_JAVA_WINDOWS = (
    Path(r"C:\Program Files\Eclipse Adoptium"),
    Path(r"C:\Program Files\Java"),
    Path(r"C:\Program Files\Microsoft"),
)


def _trouver_java_mac():
    # Spark 3.5 a besoin de Java 17 (ou 21) : on cherche une de ces versions installées sur le Mac
    sortie = subprocess.run(["/usr/libexec/java_home", "-V"], capture_output=True, text=True)
    jvms = re.findall(r"^\s*(\d+)[.\s].*?(/\S.*)$", sortie.stdout + sortie.stderr, re.MULTILINE)
    for voulue in VERSIONS_JAVA:
        for version, chemin in jvms:
            if version == voulue:
                return chemin.strip()
    raise RuntimeError("Installer Java 17 : brew install openjdk@17")


def _trouver_java_windows():
    # JDK 17 de préférence, sinon 21, dans les dossiers d'installation habituels
    for voulue in VERSIONS_JAVA:
        for dossier in DOSSIERS_JAVA_WINDOWS:
            trouves = sorted(dossier.glob(f"jdk-{voulue}*"))
            if trouves:
                return str(trouves[-1])
    # Sinon, le JAVA_HOME défini dans les variables d'environnement
    if os.environ.get("JAVA_HOME"):
        return os.environ["JAVA_HOME"]
    raise RuntimeError("Installer Java 17 (https://adoptium.net) ou définir JAVA_HOME")


def _trouver_java():
    if sys.platform == "win32":
        return _trouver_java_windows()
    return _trouver_java_mac()


def _configurer_hadoop_windows():
    # Sous Windows, Spark a besoin de winutils.exe et hadoop.dll pour écrire des fichiers
    hadoop = Path(os.environ.get("HADOOP_HOME", r"C:\hadoop"))
    if not (hadoop / "bin" / "winutils.exe").exists():
        raise RuntimeError(f"winutils.exe introuvable dans {hadoop / 'bin'} : définir HADOOP_HOME")
    os.environ["HADOOP_HOME"] = str(hadoop)
    # hadoop.dll doit être dans le PATH pour que Java le charge
    os.environ["PATH"] = str(hadoop / "bin") + os.pathsep + os.environ.get("PATH", "")


def creer_session_spark(nom="Datathon - Conciergeries Paris", memoire="8g"):
    os.environ["JAVA_HOME"] = _trouver_java()
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["SPARK_LOCAL_IP"] = "127.0.0.1"
    if sys.platform == "win32":
        _configurer_hadoop_windows()

    import setuptools  # noqa: F401  (Python 3.12 : fournit distutils, encore utilisé par PySpark 3.5)
    from pyspark.sql import SparkSession

    # Session locale : tous les cœurs de la machine, mémoire driver configurable
    spark = (SparkSession.builder
             .master("local[*]")
             .appName(nom)
             .config("spark.driver.memory", memoire)
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.ui.showConsoleProgress", "false")
             .getOrCreate())
    spark.sparkContext.setLogLevel("ERROR")
    return spark
