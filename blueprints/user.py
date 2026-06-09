from flask import Blueprint, request, jsonify, g
from extensions import db, logger, NotFoundException, ForbiddenException, require_auth


user_bp = Blueprint('user', __name__, url_prefix='/api/users',
                    template_folder='templates',
                    static_folder='static')


@user_bp.before_request
def before_user_request():
    logger.info(f"[user_bp] before_request: {request.method} {request.path}")
    g.user_bp_start_time = None


@user_bp.after_request
def after_user_request(response):
    logger.info(f"[user_bp] after_request: {response.status_code}")
    return response


@user_bp.errorhandler(404)
def user_not_found(e):
    path = request.path
    user_id = path.rstrip('/').split('/')[-1]
    return jsonify({
        'code': 404,
        'error': 'user_not_found',
        'user_id': user_id,
        'message': f'User {user_id} not found',
    }), 404


@user_bp.errorhandler(NotFoundException)
def handle_user_not_found(e):
    return jsonify({
        'code': 404,
        'error': 'user_not_found',
        'user_id': e.data.get('user_id'),
        'message': e.message,
    }), 404


@user_bp.app_template_filter('mask_email')
def mask_email(email):
    if not email or '@' not in email:
        return email
    name, domain = email.split('@', 1)
    if len(name) <= 2:
        return name[0] + '***@' + domain
    return name[0] + '***' + name[-1] + '@' + domain


@user_bp.route('/', methods=['GET'])
@require_auth
def list_users():
    current_user = g.current_user
    users = db.list_users()
    result = []
    for user in users:
        if current_user['role'] == 'auditor':
            u = {k: v for k, v in user.items() if k != 'password_hash'}
        elif current_user['role'] == 'admin':
            u = user.copy()
        else:
            u = {k: v for k, v in user.items() if k not in ('password_hash', 'email')}
        result.append(u)
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result,
    })


@user_bp.route('/<user_id>', methods=['GET'])
@require_auth
def get_user(user_id):
    current_user = g.current_user
    user = db.get_user_by_id(user_id)
    if not user:
        raise NotFoundException('User not found', data={'user_id': user_id})

    if current_user['role'] == 'auditor':
        user = {k: v for k, v in user.items() if k != 'password_hash'}
    elif current_user['role'] == 'admin':
        user = user.copy()
    elif current_user['id'] == user_id:
        user = {k: v for k, v in user.items() if k != 'password_hash'}
    else:
        raise ForbiddenException('You can only view your own profile')

    return jsonify({
        'code': 0,
        'message': 'success',
        'data': user,
    })


@user_bp.route('/<user_id>', methods=['PUT'])
@require_auth
def update_user(user_id):
    current_user = g.current_user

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


@user_bp.route('/', methods=['POST'])
@require_auth
def create_user():
    current_user = g.current_user
    if current_user['role'] != 'admin':
        raise ForbiddenException('Only admin can create users')

    data = request.get_json() or {}
    if not data.get('username') or not data.get('email'):
        from extensions import ValidationException
        raise ValidationException('username and email are required')

    user_data = {
        'username': data['username'],
        'email': data['email'],
        'role': data.get('role', 'user'),
        'password_hash': data.get('password_hash', 'hashed_default'),
        'created_at': __import__('datetime').datetime.utcnow().isoformat() + 'Z',
    }
    user = db.create_user(user_data)

    result = {k: v for k, v in user.items() if k != 'password_hash'}
    return jsonify({
        'code': 0,
        'message': 'success',
        'data': result,
    }), 201


@user_bp.route('/<user_id>', methods=['DELETE'])
@require_auth
def delete_user(user_id):
    current_user = g.current_user
    if current_user['role'] != 'admin':
        raise ForbiddenException('Only admin can delete users')

    if not db.get_user_by_id(user_id):
        raise NotFoundException('User not found', data={'user_id': user_id})

    db.delete_user(user_id)
    return jsonify({
        'code': 0,
        'message': 'User deleted successfully',
    })
