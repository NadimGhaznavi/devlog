from typing import Final


class DDevLog:
    VERSION: Final[str] = "2.1.3"
    NAME: Final[str] = "devlog"
    SERVICE_USER: Final[str] = "devlog"
    BASE_DIR: Final[str] = "/opt/prod/devlog"
    CONFIG_FILE: Final[str] = "/opt/prod/devlog/conf/devlog.json"
    DATABASE_HOST: Final[str] = "db.lab.osoyalce.com"
    DATABASE_PORT: Final[int] = 3306
    CMDB_TYPE: Final[str] = "application"
    CMDB_SUBTYPE: Final[str] = "time-tracker"
    CMDB_SUPPLIER: Final[str] = "Nadim-Daniel"
    CMDB_CODENAME: Final[str] = "Viperfish"
    CMDB_COMPONENTS = (("Configuration", "/opt/prod/devlog/conf"),)
    CMDB_DATABASES = (("DevLog", "devlog"),)
    CMDB_NETWORK = (("http", "0.0.0.0", 19700), ("zmq", "0.0.0.0", 19701))
