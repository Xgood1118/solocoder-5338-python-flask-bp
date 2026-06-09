from flask import Blueprint, request, jsonify, g
from datetime import datetime
from extensions import (db, logger, NotFoundException,
                        ForbiddenException, UnauthorizedException)


product_bp = Blueprint('product', __name__, url_prefix='/api/products',
                       template_folder='templates',
                       static_folder='static')


@product_bp.before_request
def before_product_request():
    logger.info(f"[product_bp] before_request: {request.method} {request.path}")
    g.product_bp_start_time = datetime.utcnow()

    if request.method in ('POST', 'PUT', 'DELETE'):
        token = request.headers.get('X-User-Token')
        user = db.get_user_by_token(token)
        if not user:
            raise UnauthorizedException('Authentication required for write operations')
        g.current_user = user
    else:
        token = request.headers.get('X-User-Token')
        user = db.get_user_by_token(token)
        g.current_user = user if user else None


@product_bp.after_request
def after_product_request(response):
    if hasattr(g, 'product_bp_start_time'):
        elapsed = (datetime.utcnow() - g.product_bp_start_time).total_seconds() * 1000
        logger.info(f"[product_bp] after_request: {response.status_code}, {elapsed:.2f}ms")
    return response


@product_bp.errorhandler(404)
def product_not_found(e):
    return jsonify({
        'code': 404,
        'error': 'product_not_found',
        'message': 'Product not found',
    }), 404


@product_bp.app_template_filter('format_price')
def format_price(price):
    return f"${price:.2f}"


@product_bp.route('/', methods=['GET'])
def list_products():
    products = db.list_products()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': products,
    })


@product_bp.route('/<product_id>', methods=['GET'])
def get_product(product_id):
    product = db.get_product(product_id)
    if not product:
        raise NotFoundException('Product not found', data={'product_id': product_id})
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': product,
    })


@product_bp.route('/', methods=['POST'])
def create_product():
    user = g.current_user
    if user['role'] != 'admin':
        raise ForbiddenException('Only admin can create products')

    data = request.get_json() or {}
    if not data.get('name') or data.get('price') is None:
        from extensions import ValidationException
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


@product_bp.route('/<product_id>', methods=['PUT'])
def update_product(product_id):
    user = g.current_user
    if user['role'] != 'admin':
        raise ForbiddenException('Only admin can update products')

    if not db.get_product(product_id):
        raise NotFoundException('Product not found', data={'product_id': product_id})

    data = request.get_json() or {}
    allowed_fields = ['name', 'price', 'stock']
    update_data = {k: v for k, v in data.items() if k in allowed_fields}

    product = db.update_product(product_id, update_data)
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': product,
    })


@product_bp.route('/<product_id>', methods=['DELETE'])
def delete_product(product_id):
    user = g.current_user
    if user['role'] != 'admin':
        raise ForbiddenException('Only admin can delete products')

    if not db.get_product(product_id):
        raise NotFoundException('Product not found', data={'product_id': product_id})

    db.delete_product(product_id)
    return jsonify({
        'code': 0,
        'message': 'Product deleted successfully',
    })
