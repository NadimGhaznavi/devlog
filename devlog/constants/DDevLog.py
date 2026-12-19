from typing import Final


class DDevLog:
    VERSION: Final[str] = "1.0.1"
    NAME: Final[str] = "devlog"
    SERVICE_USER: Final[str] = "devlog"
    BASE_DIR: Final[str] = "/opt/prod/devlog"
    CONFIG_FILE: Final[str] = "/opt/prod/devlog/conf/devlog.json"
    DATABASE_ENV: Final[str] = "/opt/prod/devlog/conf/database.env"
    DATABASE_KEYS: Final = ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD",
                            "DB_PASSWORD_FILE", "DB_SOCKET", "DB_SSL_CA")
    CMDB_TYPE: Final[str] = "application"
    CMDB_SUBTYPE: Final[str] = "time-tracker"
    CMDB_SUPPLIER: Final[str] = "Nadim-Daniel"
    CMDB_CODENAME: Final[str] = "Yardang"
    CMDB_COMPONENTS = (("Configuration", "/opt/prod/devlog/conf"),)
    CMDB_DATABASES = (("DevLog", "devlog"),)
    CMDB_NETWORK = (("http", "0.0.0.0", 19700), ("zmq", "0.0.0.0", 19701))
