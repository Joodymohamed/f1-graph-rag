import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("create_kg", ROOT / "ms1_2" / "Create_kg.py")
create_kg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(create_kg)

create_kg.BASE_DIR = str(ROOT / "dataset")
original_read_config = create_kg.read_config
create_kg.read_config = lambda path=os.path.join(ROOT, "config.txt"): original_read_config(path)

if __name__ == "__main__":
    create_kg.main()
