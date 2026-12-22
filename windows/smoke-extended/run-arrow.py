# Copyright (c) 2026 vesoft inc. All rights reserved.

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlparse


class ObjectStore(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.paths.add(('HEAD', urlparse(self.path).path))
        if urlparse(self.path).path != '/sdk-bucket/probe':
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Length', '5')
        self.send_header('Last-Modified', 'Mon, 01 Jul 2024 00:00:00 GMT')
        self.send_header('ETag', '"sample"')
        self.end_headers()

    def do_GET(self):
        path = urlparse(self.path).path
        self.paths.add(('GET', path))
        if path != '/storage/v1/b/sdk-bucket/o/probe':
            self.send_error(404)
            return
        metadata = json.dumps({
            'kind': 'storage#object', 'name': 'probe', 'bucket': 'sdk-bucket',
            'size': '5', 'generation': '1', 'updated': '2024-07-01T00:00:00Z'
        }).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(metadata)))
        self.end_headers()
        self.wfile.write(metadata)


paths = set()
ObjectStore.paths = paths
with ThreadingHTTPServer(('127.0.0.1', 0), ObjectStore) as server:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory() as scratch:
            parquet_file = Path(scratch) / 'probe.parquet'
            endpoint = f'127.0.0.1:{server.server_port}'
            subprocess.run([*sys.argv[1:],
                            f'Z:{parquet_file}' if os.name != 'nt' else str(parquet_file), endpoint],
                           env=os.environ | {'DISPLAY': ''}, check=True, timeout=45)
        assert ('HEAD', '/sdk-bucket/probe') in paths
        assert ('GET', '/storage/v1/b/sdk-bucket/o/probe') in paths
        print('Arrow Parquet Dataset, ORC, S3 and GCS Wine smoke passed')
    finally:
        server.shutdown()
        thread.join()
