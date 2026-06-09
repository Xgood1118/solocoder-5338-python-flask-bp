from flask import Blueprint, request, jsonify, g
from datetime import datetime
from extensions import db, logger, cache, RateLimitException


common_bp = Blueprint('common', __name__, url_prefix='/api/common',
                      template_folder='templates',
                      static_folder='static')


@common_bp.before_request
def before_common_request():
    logger.info(f"[common_bp] before_request: {request.method} {request.path}")
    g.common_bp_start_time = datetime.utcnow()
    _check_rate_limit()


def _check_rate_limit():
    ip = request.remote_addr or 'unknown'
    minute_key = datetime.utcnow().strftime('%Y-%m-%d-%H-%M')
    cache_key = f"ratelimit:common:{ip}:{minute_key}"
    current = cache.get(cache_key)
    if current is None:
        current = 0

    limit = 30
    if current >= limit:
        raise RateLimitException(
            'Rate limit exceeded',
            data={'limit': limit, 'current': current, 'ip': ip}
        )

    cache.set(cache_key, current + 1, timeout=60)


@common_bp.after_request
def after_common_request(response):
    if hasattr(g, 'common_bp_start_time'):
        elapsed = (datetime.utcnow() - g.common_bp_start_time).total_seconds() * 1000
        logger.info(f"[common_bp] after_request: {response.status_code}, {elapsed:.2f}ms")
    return response


@common_bp.errorhandler(404)
def common_not_found(e):
    return jsonify({
        'code': 404,
        'error': 'common_resource_not_found',
        'message': 'Resource not found',
    }), 404


@common_bp.route('/captcha', methods=['GET'])
def get_captcha():
    import uuid
    captcha_id = str(uuid.uuid4())
    mock_code = 'A1B2C3'
    cache.set(f"captcha:{captcha_id}", mock_code, timeout=300)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': {
            'captcha_id': captcha_id,
            'expires_in': 300,
        },
    })


@common_bp.route('/config', methods=['GET'])
def get_config():
    config_data = {
        'app_name': 'Flask Blueprint Demo',
        'version': '2.0.0',
        'features': {
            'user_registration': True,
            'order_system': True,
            'admin_panel': True,
        },
    }
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': config_data,
    })


@common_bp.route('/health', methods=['GET'])
def health_check():
    return jsonify({
        'code': 0,
        'message': 'ok',
        'data': {
            'status': 'healthy',
            'timestamp': datetime.utcnow().isoformat() + 'Z',
        },
    })


@common_bp.route('/echo', methods=['POST'])
def echo():
    data = request.get_json() or {}
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': {
            'echo': data,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
        },
    })
