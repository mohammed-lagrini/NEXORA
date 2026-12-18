"""Redacted discovery diagnostics. No raw transport error, secrets or private endpoints."""
import http.client, socket, ssl
from urllib.error import HTTPError, URLError

class SourceFailure(Exception):
    def __init__(self, code):
        self.code=code
        super().__init__(code)

def classify_failure(error):
    if isinstance(error,SourceFailure): return error.code
    if isinstance(error,HTTPError): return "HTTP_"+str(error.code)
    if isinstance(error,URLError) and isinstance(error.reason,BaseException):
        return classify_failure(error.reason)
    if isinstance(error,socket.gaierror): return "DNS_FAILED"
    if isinstance(error,ssl.SSLCertVerificationError): return "TLS_CERTIFICATE_REJECTED"
    if isinstance(error,ssl.SSLError): return "TLS_HANDSHAKE_FAILED"
    if isinstance(error,TimeoutError): return "CONNECTION_TIMEOUT"
    if isinstance(error,ConnectionRefusedError): return "CONNECTION_REFUSED"
    if isinstance(error,(ConnectionError,OSError,http.client.HTTPException)): return "NETWORK_FAILED"
    if isinstance(error,(ValueError,LookupError)): return "SOURCE_NOT_ADMITTED"
    return "SOURCE_FAILED"
