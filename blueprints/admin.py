from flask import Blueprint, request, jsonify, g
from datetime import datetime
from extensions import db, logger, require_admin


admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin',
                     subdomain='admin',
                     template_folder='templates',
                     static_folder='static')


@admin_bp.before_request
@require_admin
def before_admin_request():
    logger.info(f"[admin_bp] before_request: {request.method} {request.path} by admin")
    g.admin_bp_start_time = datetime.utcnow()


@admin_bp.after_request
def after_admin_request(response):
    if hasattr(g, 'admin_bp_start_time'):
        elapsed = (datetime.utcnow() - g.admin_bp_start_time).total_seconds() * 1000
        logger.info(f"[admin_bp] after_request: {response.status_code}, {elapsed:.2f}ms")
    return response


@admin_bp.errorhandler(404)
def admin_not_found(e):
    return jsonify({
        'code': 404,
        'error': 'admin_resource_not_found',
        'message': 'Admin resource not found',
    }), 404


@admin_bp.route('/dashboard', methods=['GET'])
def dashboard():
    stats = {
        'total_users': len(db.users),
        'total_products': len(db.products),
        'total_orders': len(db.orders),
    }
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': stats,
    })


@admin_bp.route('/users', methods=['GET'])
def list_users():
    users = db.list_users()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': users,
    })


@admin_bp.route('/users/<user_id>', methods=['GET'])
def get_user(user_id):
    from extensions import NotFoundException
    user = db.get_user_by_id(user_id)
    if not user:
        raise NotFoundException('User not found', data={'user_id': user_id})
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': user,
    })


@admin_bp.route('/orders', methods=['GET'])
def list_orders():
    orders = db.list_orders()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': orders,
    })


@admin_bp.route('/products', methods=['GET'])
def list_products():
    products = db.list_products()
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': products,
    })


@admin_bp.route('/blueprints/status', methods=['GET'])
def blueprint_status():
    from app import blueprint_lifecycle
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': {
            name: info['status'] for name, info in blueprint_lifecycle.items()
        },
    })
