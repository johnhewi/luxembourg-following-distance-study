#!/usr/bin/env python3
"""Typeset the Markdown paper using local figures and fonts."""
import argparse
from pathlib import Path

import markdown
from weasyprint import HTML

PAPER = Path(__file__).resolve().parents[1] / 'paper'

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review', action='store_true', help='Typeset the companion evidence review')
    args = parser.parse_args()
    source = PAPER.parent / 'literature' / 'REVIEW.md' if args.review else PAPER / 'paper.md'
    title = source.read_text().splitlines()[0].lstrip('# ')
    body = markdown.markdown(source.read_text(), extensions=['tables', 'sane_lists'])
    document = ('<!doctype html><html lang="en"><meta charset="utf-8">'
                f'<title>{title}</title>'
                '<body>' + body + '</body></html>')
    HTML(string=document, base_url=str(source.parent) + '/').write_pdf(
        source.with_suffix('.pdf'), stylesheets=[PAPER / 'paper.css'] + ([PAPER / 'review.css'] if args.review else []))
