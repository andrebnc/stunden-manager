"""Privacy-conscious application diagnostics for the existing systemd journal."""
import logging
import re
import secrets
from pathlib import Path

_LOG = logging.getLogger('uvicorn.error')
_APP_DIR = Path(__file__).resolve().parent
_SAFE_NAME = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}')
_METHODS = {'GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'}


def _name(value):
    return value if isinstance(value, str) and _SAFE_NAME.fullmatch(value) else 'unknown'


def report(operation, exc=None, *, status=None, method=None, route=None):
    """Never include exception messages, request URLs, headers, bodies or locals."""
    ref = secrets.token_hex(6)
    fields = ['sm-event', 'ref='+ref, 'operation='+_name(operation)]
    if status is not None:
        fields.append('status='+str(status) if type(status) is int else 'status=unknown')
    if method is not None:
        fields.append('method='+ (method if method in _METHODS else 'unknown'))
    if route is not None:
        fields.append('route='+_name(route))
    if exc is not None:
        fields.append('exception='+_name(type(exc).__name__))
        tb = exc.__traceback__
        location = None
        while tb is not None:
            code = tb.tb_frame.f_code
            path = Path(code.co_filename)
            if path.parent == _APP_DIR and (path.name == 'main.py' or path.name.startswith('sm_')):
                location = f'{_name(path.name)}:{tb.tb_lineno}:{_name(code.co_name)}'
            tb = tb.tb_next
        if location:
            fields.append('location='+location)
    if status is not None and type(status) is int and status >= 500:
        _LOG.error(' '.join(fields))
    else:
        _LOG.warning(' '.join(fields))
    return ref


def request_error(request, status, exc=None):
    route = request.scope.get('route')
    return report('http', exc, status=status, method=request.method,
                  route=getattr(route, 'name', 'unknown'))
