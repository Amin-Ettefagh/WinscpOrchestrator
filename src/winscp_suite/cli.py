"""CLI entrypoint for WinSCP Suite."""

from __future__ import annotations

import argparse

from .tools import mmr_transfer, porttable_download, porttable_upload, simple_download


def main() -> None:
    parser = argparse.ArgumentParser(description="WinSCP Suite")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("simple-download", help="Download a single file")
    p1.add_argument("--config", default="config.json")

    p2 = sub.add_parser("porttable-download", help="Periodic download UI")
    p2.add_argument("--config", default="config.json")

    p3 = sub.add_parser("porttable-upload", help="Periodic upload UI")
    p3.add_argument("--config", default="config.json")

    p4 = sub.add_parser("mmr-transfer", help="Mirror source to destination UI")
    p4.add_argument("--config", default="config.json")

    args = parser.parse_args()

    if args.cmd == "simple-download":
        simple_download.main(args.config)
    elif args.cmd == "porttable-download":
        porttable_download.main(args.config)
    elif args.cmd == "porttable-upload":
        porttable_upload.main(args.config)
    elif args.cmd == "mmr-transfer":
        mmr_transfer.main(args.config)


if __name__ == "__main__":
    main()
