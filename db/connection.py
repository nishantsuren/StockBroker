import os
import yaml
import psycopg2

_DEFAULT_CONFIG_PATH = 'config/database.yaml'


def _load_db_config() -> dict:
    path = os.environ.get('STOCKBROKER_DB_CONFIG', _DEFAULT_CONFIG_PATH)
    with open(path, 'r') as f:
        raw = yaml.safe_load(f)
    return raw['global']['database']


def get_connection() -> psycopg2.extensions.connection:
    """Open and return a new psycopg2 connection using config/database.yaml."""
    cfg = _load_db_config()
    return psycopg2.connect(
        host=cfg['host'],
        port=cfg['port'],
        dbname=cfg['name'],
        user=cfg['user'],
        password=cfg['password'],
    )
