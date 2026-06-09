from flask import Blueprint, request, jsonify, g
from datetime import datetime, timedelta
from extensions import db, logger, NotFoundException


v1_bp = Blueprint('v1', __name__, url_prefix='/api/v1')


V1_DEPRECATION_DATE = datetime(2024, 1, 1)
V1_SUNSET_DATE = V1_DEPRECATION_DATE + timedelta(days=180)
V1_GONE = False


@v1_bp.before_request
def before_v1_request():
    msg = "[v1_bp] before_request: " + request.method + " " + request.path + " - deprecated_access"
    logger.info(msg)
    g.v1_bp_start_time = datetime.utcnow()

    if V1_GONE:
        response = jsonify({
            'code': 410,
            'error': 'gone',
            'message': 'API v1 has been removed. Please use v2.',
            'data': {
                'deprecated_version': 'v1',
                'current_version': 'v2',
                'v2_base_url': '/api/v2',
            },
        })
        response.status_code = 410
        return response


@v1_bp.after_request
def after_v1_request(response):
    response.headers['Deprecation'] = 'true'
    response.headers['X-API-Warn'] = 'v1 will be removed'
    response.headers['Sunset'] = V1_SUNSET_DATE.strftime('%Y-%m-%dT%H:%M:%SZ')
    response.headers['X-API-Version'] = 'v1'

    if hasattr(g, 'v1_bp_start_time'):
        elapsed = (datetime.utcnow() - g.v1_bp_start_time).total_seconds() * 1000
        msg = "[v1_bp] after_request: " + str(response.status_code) + ", " + "{:.2f}".format(elapsed) + "ms"
        logger.info(msg)
    return response


@v1_bp.errorhandler(404)
def v1_not_found(e):
    return jsonify({
        'code': 404,
        'error': 'v1_not_found',
        'message': 'Resource not found in v1 API',
    }), 404


v1_user_bp = Blueprint('v1_user', __name__, url_prefix='/users')


@v1_user_bp.route('/', methods=['GET'])
def list_users_v1():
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


@v1_user_bp.route('/<user_id>', methods=['GET'])
def get_user_v1(user_id):
    user = db.get_user_by_id(user_id)
    if not user:
        raise NotFoundException('User not found', data={'user_id': user_id})
    user_data = {k: v for k, v in user.items() if k != 'password_hash'}
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': user_data,
    })


v1_bp.register_blueprint(v1_user_bp)


v1_product_bp = Blueprint('v1_product', __name__, url_prefix='/products')


@v1_product_bp.route('/', methods=['GET'])
def list_products_v1():
    products = db.list_products()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': products,
    })


@v1_product_bp.route('/<product_id>', methods=['GET'])
def get_product_v1(product_id):
    product = db.get_product(product_id)
    if not product:
        raise NotFoundException('Product not found', data={'product_id': product_id})
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': product,
    })


v1_bp.register_blueprint(v1_product_bp)


v1_order_bp = Blueprint('v1_order', __name__, url_prefix='/orders')


@v1_order_bp.route('/', methods=['GET'])
def list_orders_v1():
    orders = db.list_orders()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': orders,
    })


v1_bp.register_blueprint(v1_order_bp)
