"""Run the full ETL pipeline: extract -> transform -> load -> export.

    python run_pipeline.py                 # everything
    python run_pipeline.py --skip-extract  # rebuild from cached raw files
"""
import argparse
import logging

from etl import export, export_powerbi_web, extract, load, transform

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)-9s %(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("--skip-extract", action="store_true")
    p.add_argument("--seasons", nargs="+", default=extract.DEFAULT_SEASONS)
    a = p.parse_args()
    if not a.skip_extract:
        extract.main(a.seasons, pause=1.0)
    transform.main()
    load.main()
    export.main()
    export_powerbi_web.main()
