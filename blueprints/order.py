from flask import Blueprint, request, jsonify, g
from datetime import datetime
from extensions import (db, logger, cache, NotFoundException,
                        ForbiddenException, QuotaExceededException, require_auth)


order_bp = Blueprint('order', __name__, url_prefix='/api/orders',
                     template_folder='templates',
                     static_folder='static')


@order_bp.before_request
def before_order_request():
    logger.info(f"[order_bp] before_request: {request.method} {request.path}")
    g.order_bp_start_time = datetime.utcnow()

    token = request.headers.get('X-User-Token')
    user = db.get_user_by_token(token)
    if not user:
        from extensions import UnauthorizedException
        raise UnauthorizedException('Invalid or missing user token')
    g.current_user = user

    _check_monthly_quota(user['id'])


def _check_monthly_quota(user_id):
    month_key = datetime.utcnow().strftime('%Y-%m')
    cache_key = f"quota:order:{user_id}:{month_key}"
    current = cache.get(cache_key)
    if current is None:
        current = 0

    quota = 500
    if current >= quota:
        raise QuotaExceededException(
            'Monthly order quota exceeded',
            data={'quota': quota, 'current': current}
        )

    cache.set(cache_key, current + 1, timeout=60 * 60 * 24 * 32)


@order_bp.after_request
def after_order_request(response):
    if hasattr(g, 'order_bp_start_time'):
        elapsed = (datetime.utcnow() - g.order_bp_start_time).total_seconds() * 1000
        logger.info(f"[order_bp] after_request: {response.status_code}, {elapsed:.2f}ms")
    return response


@order_bp.errorhandler(404)
def order_not_found(e):
    return jsonify({
        'code': 404,
        'error': 'order_not_found',
        'message': 'Order not found',
    }), 404


@order_bp.route('/', methods=['GET'])
def list_orders():
    user = g.current_user
    if user['role'] == 'admin':
        orders = db.list_orders()
    else:
        orders = db.list_orders(user_id=user['id'])

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': orders,
    })


@order_bp.route('/<order_id>', methods=['GET'])
def get_order(order_id):
    user = g.current_user
    order = db.get_order(order_id)
    if not order:
        raise NotFoundException('Order not found', data={'order_id': order_id})

    if user['role'] != 'admin' and order['user_id'] != user['id']:
        raise ForbiddenException('You can only view your own orders')

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': order,
    })


@order_bp.route('/', methods=['POST'])
def create_order():
    user = g.current_user
    data = request.get_json() or {}

    if not data.get('product_id') or not data.get('quantity'):
        from extensions import ValidationException
        raise ValidationException('product_id and quantity are required')

    product = db.get_product(data['product_id'])
    if not product:
        raise NotFoundException('Product not found', data={'product_id': data['product_id']})

    order_data = {
        'user_id': user['id'],
        'product_id': data['product_id'],
        'quantity': int(data['quantity']),
        'status': data.get('status', 'pending'),
        'created_at': datetime.utcnow().isoformat() + 'Z',
    }
    order = db.create_order(order_data)

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': order,
    }), 201


@order_bp.route('/<order_id>', methods=['PUT'])
def update_order(order_id):
    user = g.current_user
    order = db.get_order(order_id)
    if not order:
        raise NotFoundException('Order not found', data={'order_id': order_id})

    if user['role'] != 'admin' and order['user_id'] != user['id']:
        raise ForbiddenException('You can only update your own orders')

    data = request.get_json() or {}
    allowed_fields = ['status', 'quantity']
    if user['role'] == 'admin':
        allowed_fields = ['status', 'quantity', 'product_id']

    update_data = {k: v for k, v in data.items() if k in allowed_fields}

    order = db.update_order(order_id, update_data)
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': order,
    })


@order_bp.route('/<order_id>', methods=['DELETE'])
def delete_order(order_id):
    user = g.current_user
    order = db.get_order(order_id)
    if not order:
        raise NotFoundException('Order not found', data={'order_id': order_id})

    if user['role'] != 'admin':
        raise ForbiddenException('Only admin can delete orders')

    db.delete_order(order_id)
    return jsonify({
        'code': 0,
        'message': 'Order deleted successfully',
    })
