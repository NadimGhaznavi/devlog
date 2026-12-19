"""Explicit, idempotent schema initialization; never performed by the server."""

import argparse
from pathlib import Path

from devlog.constants.DText import DText
from devlog.interface.Configuration import Configuration
from devlog.interface.DbMgr import DbMgr
from devlog.interface.Localizer import Localizer
from devlog.interface.TaskDb import SCHEMA, TaskDb


def main(argv=None):
    localizer = Localizer(Path(__file__).parent / "locales")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--print-schema", action="store_true", help=localizer.text(DText.SCHEMA_PRINT))
    modes.add_argument("--check", action="store_true", help=localizer.text(DText.SCHEMA_CHECK))
    args = parser.parse_args(argv)
    if args.print_schema:
        print(";\n".join(SCHEMA) + ";")
        return
    settings = Configuration(args.config)
    with DbMgr(**settings.database()) as manager:
        tasks = TaskDb(manager)
        if args.check:
            tasks.check_collation()
            tasks.health()
        else:
            tasks.initialize()
    print(localizer.text(DText.SCHEMA_VERIFIED if args.check else DText.SCHEMA_INITIALIZED))


if __name__ == "__main__":
    main()
