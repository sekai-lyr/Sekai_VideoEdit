import argparse,shutil
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("destination",type=Path);a=p.parse_args();shutil.copytree(Path(__file__).resolve().parents[1]/"template",a.destination);print(a.destination.resolve())
