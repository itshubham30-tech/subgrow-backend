import os
import mysql.connector
from urllib.parse import urlparse

def get_connection():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise Exception("DATABASE_URL not set in environment variables")

    parsed = urlparse(database_url)

    return mysql.connector.connect(
        host=parsed.hostname,
        user=parsed.username,
        password=parsed.password,
        database=parsed.path[1:],  # remove starting '/'
        port=parsed.port
    )
