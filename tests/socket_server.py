"""Run the HTTP/ZMQ integration fixture against disposable socket-only MariaDB."""
import json
from pathlib import Path
import sys

from devlog.server import main


class SocketConfiguration(main.Configuration):
    def database(self):
        return json.loads(Path(sys.argv[1]).read_text())


if __name__ == "__main__":
    main.Configuration = SocketConfiguration
    main.main(["--config", sys.argv[2]])
