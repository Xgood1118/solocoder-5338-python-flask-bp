import os
import time
import uuid
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, g

from config import config_by_name
from extensions import (db, cache, logger, AppException,
                        generate_request_id, setup_logger)
from blueprints.user import user_bp
from blueprints.order import order_bp
from blueprints.product import product_bp
from blueprints.admin import admin_bp
from blueprints.common import common_bp
from blueprints.v1 import v1_bp
from blueprints.v2 import v2_bp
from blueprints.api_subdomain import api_subdomain_bp


blueprint_lifecycle = {
    'user': {
        'status': 'active',
        'registered_at': datetime(2024, 1, 1),
        'deprecated_at': None,
        'sunset_at': None,
        'renamed_from': None,
        'redirect_until': None,
    },
    'order': {
        'status': 'active',
        'registered_at': datetime(2024, 1, 1),
        'deprecated_at': None,
        'sunset_at': None,
    },
    'product': {
        'status': 'active',
        'registered_at': datetime(2024, 1, 1),
        'deprecated_at': None,
        'sunset_at': None,
    },
    'admin': {
        'status': 'active',
        'registered_at': datetime(2024, 1, 1),
        'deprecated_at': None,
        'sunset_at': None,
    },
    'common': {
        'status': 'active',
        'registered_at': datetime(2024, 1, 1),
        'deprecated_at': None,
        'sunset_at': None,
    },
    'v1': {
        'status': 'deprecated',
        'registered_at': datetime(2023, 6, 1),
        'deprecated_at': datetime(2024, 1, 1),
        'sunset_at': datetime(2024, 1, 1) + timedelta(days=180),
    },
    'v2': {
        'status': 'active',
        'registered_at': datetime(2024, 1, 1),
        'deprecated_at': None,
        'sunset_at': None,
    },
    'member': {
        'status': 'redirect',
        'registered_at': datetime(2023, 1, 1),
        'deprecated_at': datetime(2024, 3, 1),
        'sunset_at': None,
        'renamed_to': 'user',
        'redirect_until': datetime(2024, 3, 1) + timedelta(days=30),
    },
}


slow_request_stats = {}


def check_slow_request(blueprint_name, elapsed_ms):
    if blueprint_name not in slow_request_stats:
        slow_request_stats[blueprint_name] = {'count': 0, 'total_ms': 0, 'alerted': False}

    stats = slow_request_stats[blueprint_name]
    stats['count'] += 1
    stats['total_ms'] += elapsed_ms

    if stats['count'] >= 10:
        avg_ms = stats['total_ms'] / stats['count']
        if avg_ms > 500 and not stats['alerted']:
            logger.warning(
                f'[SLOW REQUEST ALERT] Blueprint "{blueprint_name}" '
                f'average response time: {avg_ms:.2f}ms (threshold: 500ms)'
            )
            stats['alerted'] = True


def validate_subdomain_config(app):
    if app.config.get('SERVER_NAME'):
        has_subdomain_blueprints = False
        for rule in app.url_map.iter_rules():
            if rule.subdomain:
                has_subdomain_blueprints = True
                break

        if has_subdomain_blueprints:
            logger.info(
                f'Subdomain blueprints detected. '
                f'SERVER_NAME={app.config["SERVER_NAME"]}. '
                f'Ensure DNS is configured correctly.'
            )


def create_app(config_name=None):
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'default')

    app = Flask(__name__,
                template_folder='templates',
                static_folder='static')
    app.config.from_object(config_by_name[config_name])

    logger.setLevel(app.config.get('LOG_LEVEL', 'INFO'))

    @app.before_request
    def global_before_request():
        g.request_id = generate_request_id()
        g.start_time = time.time()
        g.current_blueprint = request.blueprint

        logger.info(
            f'[GLOBAL before_request] {request.method} {request.path} '
            f'| IP: {request.remote_addr} '
            f'| UA: {request.user_agent.string[:50]} '
            f'| Request-ID: {g.request_id}'
        )

    @app.after_request
    def global_after_request(response):
        elapsed = (time.time() - g.start_time) * 1000
        response.headers['X-Request-ID'] = g.request_id
        response.headers['X-Response-Time'] = f'{elapsed:.2f}ms'

        current_bp = request.blueprint
        if current_bp:
            check_slow_request(current_bp, elapsed)

        logger.info(
            f'[GLOBAL after_request] {request.method} {request.path} '
            f'| Status: {response.status_code} '
            f'| Time: {elapsed:.2f}ms '
            f'| Request-ID: {g.request_id}'
        )
        return response

    @app.teardown_request
    def teardown_request(exc=None):
        if exc is not None:
            logger.error(
                f'[GLOBAL teardown_request] Exception occurred: {type(exc).__name__}: {exc} '
                f'| Request-ID: {getattr(g, "request_id", "unknown")}'
            )
        else:
            logger.debug(
                f'[GLOBAL teardown_request] Request completed normally '
                f'| Request-ID: {getattr(g, "request_id", "unknown")}'
            )

    @app.errorhandler(AppException)
    def handle_app_exception(e):
        response = jsonify({
            'code': e.code,
            'message': e.message,
            'error_type': e.error_type,
            'data': e.data,
            'request_id': getattr(g, 'request_id', 'unknown'),
        })
        response.status_code = e.code
        logger.warning(
            f'[AppException] {e.error_type}: {e.message} '
            f'| Request-ID: {getattr(g, "request_id", "unknown")}'
        )
        return response

    @app.errorhandler(400)
    def handle_400(e):
        return jsonify({
            'code': 400,
            'message': 'Bad Request',
            'error_type': 'bad_request',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 400

    @app.errorhandler(401)
    def handle_401(e):
        return jsonify({
            'code': 401,
            'message': 'Unauthorized',
            'error_type': 'unauthorized',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 401

    @app.errorhandler(403)
    def handle_403(e):
        return jsonify({
            'code': 403,
            'message': 'Forbidden',
            'error_type': 'forbidden',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 403

    @app.errorhandler(404)
    def handle_404(e):
        return jsonify({
            'code': 404,
            'message': 'Not Found',
            'error_type': 'not_found',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 404

    @app.errorhandler(405)
    def handle_405(e):
        return jsonify({
            'code': 405,
            'message': 'Method Not Allowed',
            'error_type': 'method_not_allowed',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 405

    @app.errorhandler(429)
    def handle_429(e):
        return jsonify({
            'code': 429,
            'message': 'Too Many Requests',
            'error_type': 'rate_limit_exceeded',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 429

    @app.errorhandler(500)
    def handle_500(e):
        logger.error(
            f'[500 Error] {str(e)} '
            f'| Request-ID: {getattr(g, "request_id", "unknown")}'
        )
        return jsonify({
            'code': 500,
            'message': 'Internal Server Error',
            'error_type': 'internal_error',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 500

    @app.errorhandler(Exception)
    def handle_exception(e):
        logger.exception(
            f'[Unhandled Exception] {type(e).__name__}: {str(e)} '
            f'| Request-ID: {getattr(g, "request_id", "unknown")}'
        )
        return jsonify({
            'code': 500,
            'message': 'Internal Server Error',
            'error_type': 'internal_error',
            'request_id': getattr(g, 'request_id', 'unknown'),
        }), 500

    app.register_blueprint(common_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(product_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(v1_bp)
    app.register_blueprint(v2_bp)
    app.register_blueprint(api_subdomain_bp)

    @app.route('/', methods=['GET'])
    def index():
        return jsonify({
            'code': 0,
            'message': 'Flask Blueprint Demo API',
            'data': {
                'version': '2.0.0',
                'endpoints': {
                    'users': '/api/users',
                    'orders': '/api/orders',
                    'products': '/api/products',
                    'admin': '/api/admin',
                    'common': '/api/common',
                    'v1': '/api/v1 (deprecated)',
                    'v2': '/api/v2',
                },
            },
        })

    validate_subdomain_config(app)

    logger.info(f'App created with config: {config_name}')
    logger.info(f'Blueprints registered: {[bp.name for bp in app.blueprints.values()]}')

    return app


if __name__ == '__main__':
    app = create_app()
    port = app.config.get('PORT', 5500)
    logger.info(f'Starting server on port {port}...')
    app.run(host='0.0.0.0', port=port, debug=app.config.get('DEBUG', True))
