"""Ajusta el origen del Excel en el proyecto editable de Power BI."""

from pathlib import Path
import re


def main():
    powerbi = Path(__file__).resolve().parent
    excel = powerbi / "datos_powerbi_cqp.xlsx"
    tables = powerbi / "Tablero_CQP.SemanticModel" / "definition" / "tables"
    if not excel.is_file() or not tables.is_dir():
        raise FileNotFoundError("Conserven el Excel y el proyecto de Power BI en la misma carpeta.")

    source_pattern = re.compile(r'File\.Contents\("(?:[^"]|"")*"\)')
    excel_path = str(excel).replace('"', '""')
    replacement = f'File.Contents("{excel_path}")'
    updated = 0
    for table in sorted(tables.glob("*.tmdl")):
        content = table.read_text(encoding="utf-8")
        changed, count = source_pattern.subn(lambda match: replacement, content)
        if count:
            table.write_text(changed, encoding="utf-8")
            updated += count
    if not updated:
        raise ValueError("No encontramos los orígenes Excel en las tablas del proyecto.")
    print(f"Origen configurado en {updated} tablas: {excel}")


if __name__ == "__main__":
    main()
