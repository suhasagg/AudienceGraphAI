import sqlite3, json, hashlib, uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from .models import Snapshot

class Store:
    def __init__(self,path):
        self.path=path
        with self.db() as c:c.executescript('''CREATE TABLE IF NOT EXISTS graphs(tenant TEXT PRIMARY KEY, revision TEXT NOT NULL, body TEXT NOT NULL); CREATE TABLE IF NOT EXISTS audit(tenant TEXT NOT NULL, id TEXT NOT NULL, actor TEXT NOT NULL, revision TEXT NOT NULL, created TEXT NOT NULL, purpose TEXT NOT NULL, result_hash TEXT NOT NULL, PRIMARY KEY(tenant,id));''')
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=10)
        try:
            c.execute('PRAGMA journal_mode=WAL')
            with c:yield c
        finally:c.close()
    def replace(self,tenant,snapshot:Snapshot):
        revision=uuid.uuid4().hex
        with self.db() as c:c.execute('INSERT INTO graphs VALUES(?,?,?) ON CONFLICT(tenant) DO UPDATE SET revision=excluded.revision,body=excluded.body',(tenant,revision,snapshot.model_dump_json()))
        return revision
    def load(self,tenant):
        with self.db() as c:r=c.execute('SELECT revision,body FROM graphs WHERE tenant=?',(tenant,)).fetchone()
        if r is None:raise LookupError('no graph loaded')
        return r[0],Snapshot.model_validate_json(r[1])
    def record(self,tenant,actor,revision,purpose,result):
        # Reject if an ingestion (including consent change) raced the query.
        with self.db() as c:
            c.execute('BEGIN IMMEDIATE');r=c.execute('SELECT revision FROM graphs WHERE tenant=?',(tenant,)).fetchone()
            if r is None or r[0]!=revision:raise RuntimeError('graph changed; retry query')
            id=uuid.uuid4().hex;digest=hashlib.sha256(json.dumps(result,sort_keys=True).encode()).hexdigest()
            c.execute('INSERT INTO audit VALUES(?,?,?,?,?,?,?)',(tenant,id,actor,revision,datetime.now(timezone.utc).isoformat(),purpose,digest))
        return id
