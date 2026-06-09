import logging
import uuid
import time
from datetime import datetime, timedelta
from functools import wraps
from flask import request, jsonify, g


class Database:
    def __init__(self):
        self.users = {}
        self.orders = {}
        self.products = {}
        self._init_seed_data()

    def _init_seed_data(self):
        self.users['1'] = {
            'id': '1',
            'username': 'admin',
            'email': 'admin@example.com',
            'role': 'admin',
            'password_hash': 'hashed_admin_password',
            'created_at': '2024-01-01T00:00:00Z',
        }
        self.users['2'] = {
            'id': '2',
            'username': 'user1',
            'email': 'user1@example.com',
            'role': 'user',
            'password_hash': 'hashed_user1_password',
            'created_at': '2024-01-15T00:00:00Z',
        }
        self.users['3'] = {
            'id': '3',
            'username': 'auditor1',
            'email': 'auditor1@example.com',
            'role': 'auditor',
            'password_hash': 'hashed_auditor1_password',
            'created_at': '2024-02-01T00:00:00Z',
        }

        self.products['1'] = {
            'id': '1',
            'name': 'Product A',
            'price': 99.99,
            'stock': 100,
            'created_at': '2024-01-01T00:00:00Z',
        }
        self.products['2'] = {
            'id': '2',
            'name': 'Product B',
            'price': 199.99,
            'stock': 50,
            'created_at': '2024-01-10T00:00:00Z',
        }

        self.orders['1'] = {
            'id': '1',
            'user_id': '2',
            'product_id': '1',
            'quantity': 2,
            'status': 'completed',
            'created_at': '2024-02-01T00:00:00Z',
        }
        self.orders['2'] = {
            'id': '2',
            'user_id': '2',
            'product_id': '2',
            'quantity': 1,
            'status': 'pending',
            'created_at': '2024-02-15T00:00:00Z',
        }

    def get_user_by_token(self, token):
        if not token:
            return None
        for uid, user in self.users.items():
            if user['role'] == 'admin' and token == 'admin-token-123':
                return user
            if token == f"user-token-{uid}":
                return user
        return None

    def get_user_by_id(self, user_id):
        return self.users.get(str(user_id))

    def list_users(self):
        return list(self.users.values())

    def create_user(self, user_data):
        uid = str(len(self.users) + 1)
        user_data['id'] = uid
        self.users[uid] = user_data
        return user_data

    def update_user(self, user_id, user_data):
        uid = str(user_id)
        if uid in self.users:
            self.users[uid].update(user_data)
            return self.users[uid]
        return None

    def delete_user(self, user_id):
        uid = str(user_id)
        return self.users.pop(uid, None) is not None

    def get_product(self, product_id):
        return self.products.get(str(product_id))

    def list_products(self):
        return list(self.products.values())

    def create_product(self, product_data):
        pid = str(len(self.products) + 1)
        product_data['id'] = pid
        self.products[pid] = product_data
        return product_data

    def update_product(self, product_id, product_data):
        pid = str(product_id)
        if pid in self.products:
            self.products[pid].update(product_data)
            return self.products[pid]
        return None

    def delete_product(self, product_id):
        pid = str(product_id)
        return self.products.pop(pid, None) is not None

    def get_order(self, order_id):
        return self.orders.get(str(order_id))

    def list_orders(self, user_id=None):
        orders = list(self.orders.values())
        if user_id:
            orders = [o for o in orders if o['user_id'] == str(user_id)]
        return orders

    def create_order(self, order_data):
        oid = str(len(self.orders) + 1)
        order_data['id'] = oid
        order_data['status'] = order_data.get('status', 'pending')
        self.orders[oid] = order_data
        return order_data

    def update_order(self, order_id, order_data):
        oid = str(order_id)
        if oid in self.orders:
            self.orders[oid].update(order_data)
            return self.orders[oid]
        return None

    def delete_order(self, order_id):
        oid = str(order_id)
        return self.orders.pop(oid, None) is not None


class MockCache:
    def __init__(self):
        self._store = {}
        self._expiry = {}

    def get(self, key):
        if key in self._store:
            if key in self._expiry and self._expiry[key] < datetime.now():
                del self._store[key]
                del self._expiry[key]
                return None
            return self._store[key]
        return None

    def set(self, key, value, timeout=None):
        self._store[key] = value
        if timeout:
            self._expiry[key] = datetime.now() + timedelta(seconds=timeout)
        elif key in self._expiry:
            del self._expiry[key]

    def delete(self, key):
        self._store.pop(key, None)
        self._expiry.pop(key, None)

    def incr(self, key, delta=1):
        val = self.get(key)
        if val is None:
            val = 0
        new_val = val + delta
        self._store[key] = new_val
        return new_val

    def flush_all(self):
        self._store.clear()
        self._expiry.clear()


def setup_logger(name='flask_app', level=logging.INFO):
    logger = logging.getLogger(name)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


class AppException(Exception):
    def __init__(self, message, code=400, error_type='business_error', data=None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.error_type = error_type
        self.data = data or {}

    def to_dict(self):
        return {
            'code': self.code,
            'message': self.message,
            'error_type': self.error_type,
            'data': self.data,
        }


class UnauthorizedException(AppException):
    def __init__(self, message='Unauthorized', data=None):
        super().__init__(message, code=401, error_type='unauthorized', data=data)


class ForbiddenException(AppException):
    def __init__(self, message='Forbidden', data=None):
        super().__init__(message, code=403, error_type='forbidden', data=data)


class NotFoundException(AppException):
    def __init__(self, message='Not Found', data=None):
        super().__init__(message, code=404, error_type='not_found', data=data)


class ValidationException(AppException):
    def __init__(self, message='Validation Error', data=None):
        super().__init__(message, code=400, error_type='validation_error', data=data)


class RateLimitException(AppException):
    def __init__(self, message='Rate limit exceeded', data=None):
        super().__init__(message, code=429, error_type='rate_limit_exceeded', data=data)


class QuotaExceededException(AppException):
    def __init__(self, message='Monthly quota exceeded', data=None):
        super().__init__(message, code=429, error_type='quota_exceeded', data=data)


def generate_request_id():
    return str(uuid.uuid4())


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = request.headers.get('X-User-Token')
        user = db.get_user_by_token(token)
        if not user:
            raise UnauthorizedException('Invalid or missing user token')
        g.current_user = user
        return fn(*args, **kwargs)
    return wrapper


def require_admin(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = request.headers.get('X-Admin-Token')
        if not token or token != 'admin-token-123':
            raise ForbiddenException('Invalid or missing admin token')
        admin_user = db.get_user_by_id('1')
        g.current_user = admin_user
        return fn(*args, **kwargs)
    return wrapper


db = Database()
cache = MockCache()
logger = setup_logger()
