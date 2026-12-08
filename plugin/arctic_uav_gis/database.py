class DatabaseClient:
    def __init__(self, host, port, database, user, password):
        self.params = dict(host=host, port=int(port), dbname=database,
                           user=user, password=password, connect_timeout=5)

    def connect(self):
        try:
            import psycopg2
        except ImportError as exc:
            raise RuntimeError("В Python-окружении QGIS не найден psycopg2") from exc
        return psycopg2.connect(**self.params)

    def test_connection(self):
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT PostGIS_Full_Version()")
                return cur.fetchone()[0]

    def fetch(self, sql, params=None):
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params or {})
                columns = [d.name for d in cur.description]
                return columns, cur.fetchall()
