"""Local launcher. Render uses Gunicorn as described in render.yaml."""
import os
from waitress import serve
from app import create_app

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5000'))
    print(f'BriefReady: http://127.0.0.1:{port}')
    serve(create_app(), host='0.0.0.0', port=port)

