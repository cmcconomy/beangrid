"""data/coffee.csv (used by the JupyterLite notebook) carries the flags the site filters on."""

import csv

from beangrid.pipeline import run
from test_pipeline import D0, alpha, beta, results


def test_coffee_csv_has_the_listing_flags(settings):
    settings.min_sites_ok_ratio = 0.5
    run(settings, D0, results(alpha(), beta()))
    rows = list(csv.DictReader((settings.site_out_dir / "data" / "coffee.csv").open()))
    assert {"wholesale", "members_only", "green", "suspect", "available"} <= set(rows[0])
    assert {r["wholesale"] for r in rows} == {"False"} and {r["green"] for r in rows} == {"False"}
