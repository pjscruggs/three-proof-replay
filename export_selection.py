"""Maintainer tool to freeze the reviewed three-release intervals and parser positions."""

import argparse
import gzip
import sqlite3
import struct
import zlib
from contextlib import closing
from pathlib import Path

from archives import digest
from sources import ROOT, require, write


def open_readonly(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True))


def encode(data):
    """Record the gap since the previous leaf and its signed UTF-8 byte length."""
    end = 0
    for a, b, kind in struct.iter_unpack("<III", zlib.decompress(data)):
        if a != 0xFFFFFFFF:
            require(kind in (1, 2) and b > a, "Invalid syntax record")
            yield f"{a - end}:{b - a if kind == 2 else a - b}"
            end = b


def export(article, publication, dest):
    require(not dest.resolve().is_relative_to(ROOT), "Write the export outside the package")
    with open_readonly(article) as ledger, open_readonly(publication) as base:
        stages = dict(ledger.execute("SELECT key,value FROM run"))
        require(
            stages["audited"] == "direct-passages-v1" and stages["base"] == digest(publication),
            "Unrecognized ledger or different publication snapshot",
        )
        dest.mkdir(parents=True, exist_ok=False)
        write(
            dest / "pieces.tsv",
            "piece method mask size duplicate_of",
            ledger.execute(
                "SELECT piece_id,method,mask,size,duplicate_of FROM piece ORDER BY piece_id"
            ),
        )
        write(
            dest / "placements.tsv",
            "document start stop piece",
            ledger.execute(
                "SELECT id,start_token,stop_token,piece_id FROM credit ORDER BY id,start_token"
            ),
        )
        labels = {"GRH": "N", "Anonymous": "A", "41": "D"}
        docs = []
        with gzip.GzipFile(filename=str(dest / "leaves.tsv.gz"), mode="wb", mtime=0) as out:
            out.write(b"document\tspans\n")
            for (doc,) in ledger.execute("SELECT DISTINCT id FROM credit ORDER BY id"):
                release, sha, size, data = base.execute(
                    "SELECT repo,sha256,leaves,tokens FROM source JOIN syntax USING(id) WHERE id=?",
                    (doc,),
                ).fetchone()
                docs.append((doc, labels[release], sha, size))
                out.write(f"{doc}\t{' '.join(encode(data))}\n".encode("ascii"))
        write(dest / "documents.tsv", "document release sha256 leaves", docs)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("article", type=Path)
    p.add_argument("publication", type=Path)
    p.add_argument("dest", type=Path)
    a = p.parse_args()
    export(a.article, a.publication, a.dest)
