"""Exercise real urllib redirects without contacting Docker Hub."""
import hashlib
import importlib.util
import pathlib
import threading
import unittest
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    'inventory_container', pathlib.Path(__file__).resolve().parents[1] / 'scripts/inventory-container.py')
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


class RegistryDownloadTests(unittest.TestCase):
    def setUp(self):
        self.body = b'{"architecture":"amd64"}'
        self.digest = 'sha256:' + hashlib.sha256(self.body).hexdigest()
        self.requests = []
        requests = self.requests
        body = self.body

        class Handler(BaseHTTPRequestHandler):
            def do_GET(handler):
                requests.append((handler.path, handler.headers))
                if handler.path.startswith('/v2/'):
                    if handler.headers.get('Authorization') != 'Bearer test-token':
                        handler.send_error(401)
                        return
                    handler.send_response(307)
                    handler.send_header('Location', '/storage?signature=test-signature')
                    handler.end_headers()
                elif handler.headers.get('Authorization'):
                    handler.send_error(400, 'Multiple authentication mechanisms')
                else:
                    handler.send_response(200)
                    handler.end_headers()
                    handler.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)
        real_request = urllib.request.Request

        def local_request(url, *args, **kwargs):
            return real_request(url.replace('https://registry-1.docker.io',
                'http://127.0.0.1:' + str(self.server.server_port)), *args, **kwargs)

        self.patcher = patch.object(inventory.urllib.request, 'Request', side_effect=local_request)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_signed_blob_redirect_does_not_receive_registry_token(self):
        result = inventory.fetch_registry('library/node', 'test-token', 'blobs', self.digest)
        self.assertEqual(result, self.body)
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(self.requests[0][1]['Authorization'], 'Bearer test-token')
        self.assertIsNone(self.requests[1][1]['Authorization'])
        self.assertEqual(self.requests[0][1]['Accept'], 'application/octet-stream')

    def test_redirected_download_still_checks_digest(self):
        with self.assertRaisesRegex(ValueError, 'Digest mismatch'):
            inventory.fetch_registry('library/node', 'test-token', 'blobs', 'sha256:' + '0' * 64)

    def test_manifest_negotiation_is_preserved(self):
        inventory.fetch_registry('library/node', 'test-token', 'manifests', self.digest)
        self.assertIn('application/vnd.oci.image.manifest.v1+json', self.requests[0][1]['Accept'])
        self.assertIn('application/vnd.docker.distribution.manifest.list.v2+json',
                      self.requests[0][1]['Accept'])


if __name__ == '__main__':
    unittest.main()
