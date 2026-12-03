"""Append missing English recordings using the current natural voice profile."""
import argparse
from pathlib import Path
from audit_audio import ROOT
from generate_natural_audio import install_missing

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model-dir",type=Path,default=ROOT/"work/models")
    args=parser.parse_args()
    (ROOT/"work").mkdir(exist_ok=True)
    install_missing("en",args.model_dir)
