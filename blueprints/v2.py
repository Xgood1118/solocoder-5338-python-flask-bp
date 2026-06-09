from flask import Blueprint, request, jsonify, g
from datetime import datetime
from extensions import db, logger


v2_bp = Blueprint('v2', __name__, url_prefix='/api/v2')


@v2_bp.before_request
def before_v2_request():
    logger.info(f"[v2_bp] before_request: {request.method} {request.path}")
    g.v2_bp_start_time = datetime.utcnow()


@v2_bp.after_request
def after_v2_request(response):
    response.headers['X-API-Version'] = 'v2'
    if hasattr(g, 'v2_bp_start_time'):
        elapsed = (datetime.utcnow() - g.v2_bp_start_time).total_seconds() * 1000
        logger.info(f"[v2_bp] after_request: {response.status_code}, {elapsed:.2f}ms")
    return response


@v2_bp.errorhandler(404)
def v2_not_found(e):
    return jsonify({
        'code': 404,
        'error': 'v2_not_found',
        'message': 'Resource not found in v2 API',
    }), 404


v2_user_bp = Blueprint('v2_user', __name__, url_prefix='/users')


@v2_user_bp.route('/', methods=['GET'])
def list_users_v2():
    token = request.headers.get('X-User-Token')
    user = db.get_user_by_token(token)
    if not user:
        from extensions import UnauthorizedException
        raise UnauthorizedException('Authentication required')

    users = db.list_users()
    result = []
    for u in users:
        if user['role'] == 'admin':
            item = u.copy()
        elif user['role'] == 'auditor':
            item = {k: v for k, v in u.items() if k != 'password_hash'}
        else:
            item = {k: v for k, v in u.items() if k not in ('password_hash', 'email')}
        result.append(item)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': {
            'items': result,
            'total': len(result),
            'page': 1,
            'page_size': len(result),
        },
    })


@v2_user_bp.route('/<user_id>', methods=['GET'])
def get_user_v2(user_id):
    from extensions import NotFoundException, ForbiddenException
    token = request.headers.get('X-User-Token')
    current_user = db.get_user_by_token(token)
    if not current_user:
        from extensions import UnauthorizedException
        raise UnauthorizedException('Authentication required')

    user = db.get_user_by_id(user_id)
    if not user:
        raise NotFoundException('User not found', data={'user_id': user_id})

    if current_user['role'] == 'auditor':
        user_data = {k: v for k, v in user.items() if k != 'password_hash'}
    elif current_user['role'] == 'admin':
        user_data = user.copy()
    elif current_user['id'] == user_id:
        user_data = {k: v for k, v in user.items() if k != 'password_hash'}
    else:
        raise ForbiddenException('You can only view your own profile')

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': user_data,
    })


@v2_user_bp.route('/<user_id>', methods=['PUT'])
def update_user_v2(user_id):
    from extensions import NotFoundException, ForbiddenException, ValidationException
    token = request.headers.get('X-User-Token')
    current_user = db.get_user_by_token(token)
    if not current_user:
        from extensions import UnauthorizedException
        raise UnauthorizedException('Authentication required')

    if current_user['role'] != 'admin' and current_user['id'] != user_id:
        raise ForbiddenException('You can only update your own profile')

    data = request.get_json() or {}
    allowed_fields = ['username', 'email']
    if current_user['role'] == 'admin':
        allowed_fields.append('role')

    update_data = {k: v for k, v in data.items() if k in allowed_fields}

    user = db.update_user(user_id, update_data)
    if not user:
        raise NotFoundException('User not found', data={'user_id': user_id})

    result = {k: v for k, v in user.items() if k != 'password_hash'}
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result,
    })


v2_bp.register_blueprint(v2_user_bp)


v2_product_bp = Blueprint('v2_product', __name__, url_prefix='/products')


@v2_product_bp.route('/', methods=['GET'])
def list_products_v2():
    products = db.list_products()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': {
            'items': products,
            'total': len(products),
        },
    })


@v2_product_bp.route('/<product_id>', methods=['GET'])
def get_product_v2(product_id):
    from extensions import NotFoundException
    product = db.get_product(product_id)
    if not product:
        raise NotFoundException('Product not found', data={'product_id': product_id})
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': product,
    })


@v2_product_bp.route('/', methods=['POST'])
def create_product_v2():
    from extensions import ForbiddenException, ValidationException
    token = request.headers.get('X-User-Token')
    user = db.get_user_by_token(token)
    if not user:
        from extensions import UnauthorizedException
        raise UnauthorizedException('Authentication required')
    if user['role'] != 'admin':
        raise ForbiddenException('Only admin can create products')

    data = request.get_json() or {}
    if not data.get('name') or data.get('price') is None:
        raise ValidationException('name and price are required')

    product_data = {
        'name': data['name'],
        'price': float(data['price']),
        'stock': int(data.get('stock', 0)),
        'created_at': datetime.utcnow().isoformat() + 'Z',
    }
    product = db.create_product(product_data)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': product,
    }), 201


v2_bp.register_blueprint(v2_product_bp)


v2_order_bp = Blueprint('v2_order', __name__, url_prefix='/orders')


@v2_order_bp.route('/', methods=['GET'])
def list_orders_v2():
    token = request.headers.get('X-User-Token')
    user = db.get_user_by_token(token)
    if not user:
        from extensions import UnauthorizedException
        raise UnauthorizedException('Authentication required')

    if user['role'] == 'admin':
        orders = db.list_orders()
    else:
        orders = db.list_orders(user_id=user['id'])

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': {
            'items': orders,
            'total': len(orders),
        },
    })


v2_bp.register_blueprint(v2_order_bp)
