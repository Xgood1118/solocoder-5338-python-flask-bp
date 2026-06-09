from flask import Blueprint, request, jsonify, g
from datetime import datetime
from extensions import db, logger


api_subdomain_bp = Blueprint('api_subdomain', __name__, subdomain='api')


@api_subdomain_bp.before_request
def before_api_subdomain_request():
    logger.info(f"[api_subdomain] before_request: {request.method} {request.path}")
    g.api_subdomain_start_time = datetime.utcnow()


@api_subdomain_bp.after_request
def after_api_subdomain_request(response):
    response.headers['X-Served-By'] = 'api.example.com'
    if hasattr(g, 'api_subdomain_start_time'):
        elapsed = (datetime.utcnow() - g.api_subdomain_start_time).total_seconds() * 1000
        logger.info(f"[api_subdomain] after_request: {response.status_code}, {elapsed:.2f}ms")
    return response


api_users_bp = Blueprint('api_subdomain_users', __name__, url_prefix='/users')


@api_users_bp.route('/', methods=['GET'])
def list_users():
    token = request.headers.get('X-User-Token')
    user = db.get_user_by_token(token)
    if not user:
        from extensions import UnauthorizedException
        raise UnauthorizedException('Authentication required')

    users = db.list_users()
    result = []
    for u in users:
        item = {k: v for k, v in u.items() if k != 'password_hash'}
        result.append(item)
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result,
    })


api_subdomain_bp.register_blueprint(api_users_bp)


api_products_bp = Blueprint('api_subdomain_products', __name__, url_prefix='/products')


@api_products_bp.route('/', methods=['GET'])
def list_products():
    products = db.list_products()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': products,
    })


api_subdomain_bp.register_blueprint(api_products_bp)


api_common_bp = Blueprint('api_subdomain_common', __name__, url_prefix='/common')


@api_common_bp.route('/health', methods=['GET'])
def health():
    return jsonify({
        'code': 0,
        'message': 'ok',
        'data': {
            'status': 'healthy',
            'subdomain': 'api',
        },
    })


api_subdomain_bp.register_blueprint(api_common_bp)
