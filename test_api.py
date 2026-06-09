import urllib.request
import json


def test_get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())
            return resp.status, dict(resp.headers), data
    except urllib.error.HTTPError as e:
        data = json.loads(e.read().decode())
        return e.code, dict(e.headers), data


def test_post(url, data=None, headers=None):
    import urllib.parse
    req = urllib.request.Request(url, headers=headers or {}, method='POST')
    if data:
        req.add_header('Content-Type', 'application/json')
        req.data = json.dumps(data).encode()
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())
            return resp.status, dict(resp.headers), data
    except urllib.error.HTTPError as e:
        data = json.loads(e.read().decode())
        return e.code, dict(e.headers), data


print('=== 1. Test Homepage ===')
status, headers, data = test_get('http://127.0.0.1:5500/')
print(f'Status: {status}')
print(f'Message: {data.get("message")}')
print()

print('=== 2. Test Products (public GET) ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/products/')
print(f'Status: {status}')
print(f'Count: {len(data.get("data", []))}')
print()

print('=== 3. Test User list WITHOUT token (should 401) ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/users/')
print(f'Status: {status}')
print(f'Error: {data.get("error_type")}')
print()

print('=== 4. Test User list WITH user token ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/users/',
    headers={'X-User-Token': 'user-token-2'})
print(f'Status: {status}')
print(f'User count: {len(data.get("data", []))}')
print()

print('=== 5. Test v1 API (should have Deprecation header) ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/v1/users/')
print(f'Status: {status}')
print(f'Deprecation header: {headers.get("Deprecation")}')
print(f'X-API-Warn: {headers.get("X-API-Warn")}')
print(f'Sunset: {headers.get("Sunset")}')
print()

print('=== 6. Test v2 API ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/v2/products/')
print(f'Status: {status}')
print(f'X-API-Version: {headers.get("X-API-Version")}')
print()

print('=== 7. Test Common/Health ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/common/health')
print(f'Status: {status}')
print(f'Health: {data.get("data", {}).get("status")}')
print()

print('=== 8. Test 404 (global) ===')
status, headers, data = test_get('http://127.0.0.1:5500/nonexistent')
print(f'Status: {status}')
print(f'Error type: {data.get("error_type")}')
print(f'Request ID: {data.get("request_id")}')
print()

print('=== 9. Test User 404 (blueprint-level) ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/users/999',
    headers={'X-User-Token': 'admin-token-123'})
print(f'Status: {status}')
print(f'Error: {data.get("error")}')
print(f'User ID: {data.get("user_id")}')
print()

print('=== 10. Test X-Request-ID and X-Response-Time headers ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/common/health')
print(f'X-Request-ID: {headers.get("X-Request-ID")}')
print(f'X-Response-Time: {headers.get("X-Response-Time")}')
print()

print('=== 11. Test Product POST without token (should 401) ===')
status, headers, data = test_post('http://127.0.0.1:5500/api/products/',
    data={'name': 'Test', 'price': 10.0})
print(f'Status: {status}')
print(f'Error: {data.get("error_type")}')
print()

print('=== 12. Test Auditor role (no password_hash) ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/users/2',
    headers={'X-User-Token': 'user-token-3'})
print(f'Status: {status}')
user_data = data.get('data', {})
print(f'Has password_hash: {"password_hash" in user_data}')
print(f'Username: {user_data.get("username")}')
print()

print('=== 13. Test Order without token (should 401) ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/orders/')
print(f'Status: {status}')
print(f'Error: {data.get("error_type")}')
print()

print('=== 14. Test Order with user token ===')
status, headers, data = test_get('http://127.0.0.1:5500/api/orders/',
    headers={'X-User-Token': 'user-token-2'})
print(f'Status: {status}')
print(f'Order count: {len(data.get("data", []))}')
print()

print('=== All tests completed ===')
