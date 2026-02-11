from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import requests
import os
from dotenv import load_dotenv
from pathlib import Path


# Load .env from parent directory
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)


app = Flask(__name__)
app.secret_key = os.urandom(24)


# Get backend URL from environment
BACKEND_PORT = int(os.getenv('BACKEND_PORT', 5050))
BACKEND_FULL_URL = f"{str(os.getenv('BACKEND_URL'))}:{BACKEND_PORT}"
FRONTEND_PORT = int(os.getenv('FRONTEND_PORT', 3000))


print("=" * 80)
print("🚀 Flask Frontend Starting...")
print(f"📡 Backend URL: {BACKEND_FULL_URL}")
print(f"🌐 Frontend Port: {FRONTEND_PORT}")
print(f"🔧 Frontend URL: {os.getenv('BACKEND_URL')}:{FRONTEND_PORT}")
print("=" * 80)


@app.route('/')
def index():
    """Home page"""
    print(f"🏠 Home page accessed from {request.remote_addr}")
    if 'session_id' in session:
        print(f"   ✅ User has session, redirecting to dashboard")
        return redirect(url_for('dashboard'))
    print(f"   ℹ️  No session, showing login page")
    return render_template('index.html')


@app.route('/login')
def login():
    """Initiate login"""
    print("=" * 80)
    print("🔑 LOGIN INITIATED")
    print(f"   Client IP: {request.remote_addr}")
    print(f"   User Agent: {request.headers.get('User-Agent', 'Unknown')[:50]}...")
    
    try:
        print(f"📡 Calling backend: {BACKEND_FULL_URL}/api/auth/login")
        response = requests.get(f"{BACKEND_FULL_URL}/api/auth/login")
        
        print(f"✅ Backend response: {response.status_code}")
        
        if response.status_code != 200:
            print(f"❌ Backend error: {response.text}")
            return f"Backend error: {response.status_code}<br>{response.text}", 500
        
        data = response.json()
        
        print(f"📝 Response data:")
        print(f"   Auth URL: {data['auth_url'][:80]}...")
        print(f"   State: {data['state'][:20]}...")
        print(f"🔄 Redirecting to GitLab authorization page...")
        print("=" * 80)
        
        return redirect(data['auth_url'])
        
    except requests.exceptions.ConnectionError as e:
        print(f"❌ Connection error: Cannot reach backend at {BACKEND_FULL_URL}")
        print(f"   Error: {str(e)}")
        return f"Cannot connect to backend at {BACKEND_FULL_URL}<br>Is the backend running?", 500
    except requests.exceptions.Timeout:
        print(f"❌ Timeout: Backend took too long to respond")
        return f"Backend timeout at {BACKEND_FULL_URL}", 500
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return f"Error: {str(e)}<br>Backend URL: {BACKEND_FULL_URL}", 500


@app.route('/dashboard')
def dashboard():
    """Dashboard - shows projects"""
    print("=" * 80)
    print("📊 DASHBOARD ACCESS")
    
    session_id = request.args.get('session_id')
    
    print(f"   Session ID from URL: {session_id[:20] + '...' if session_id else 'None'}")
    print(f"   Session ID in cookie: {session.get('session_id', 'None')[:20] + '...' if session.get('session_id') else 'None'}")
    print(f"   Client IP: {request.remote_addr}")
    
    if session_id:
        print(f"   ✅ Setting session from URL parameter")
        session['session_id'] = session_id
    elif 'session_id' not in session:
        print(f"   ❌ No session found, redirecting to home")
        print("=" * 80)
        return redirect(url_for('index'))
    else:
        session_id = session['session_id']
        print(f"   ✅ Using session from cookie")
    
    try:
        # Get user info
        print(f"📡 Fetching user info...")
        user_response = requests.get(
            f"{BACKEND_FULL_URL}/api/user",
            params={'session_id': session_id}
        )
        
        print(f"   Response: {user_response.status_code}")
        
        if user_response.status_code != 200:
            print(f"❌ User fetch failed: {user_response.status_code}")
            print(f"   Response: {user_response.text[:200]}")
            session.clear()
            print("=" * 80)
            return f"Error fetching user: {user_response.status_code}<br>{user_response.text}", user_response.status_code
        
        user = user_response.json()
        print(f"✅ User loaded: {user.get('name', 'Unknown')} (@{user.get('username', 'unknown')})")
        
        # Get projects
        print(f"📡 Fetching projects...")
        projects_response = requests.get(
            f"{BACKEND_FULL_URL}/api/projects",
            params={'session_id': session_id, 'per_page': 50}
        )
        
        print(f"   Response: {projects_response.status_code}")
        
        if projects_response.status_code != 200:
            print(f"❌ Projects fetch failed: {projects_response.status_code}")
            print(f"   Response: {projects_response.text[:200]}")
            session.clear()
            print("=" * 80)
            return f"Error fetching projects: {projects_response.status_code}<br>{projects_response.text}", projects_response.status_code
        
        projects = projects_response.json()
        print(f"✅ Loaded {len(projects)} projects")
        print(f"🎉 Dashboard ready to render")
        print("=" * 80)
        
        return render_template('projects.html', user=user, projects=projects)
        
    except requests.exceptions.ConnectionError as e:
        print(f"❌ Connection error: Cannot reach backend")
        print(f"   Error: {str(e)}")
        session.clear()
        print("=" * 80)
        return f"Cannot connect to backend at {BACKEND_FULL_URL}", 500
    except Exception as e:
        print(f"❌ Dashboard error: {str(e)}")
        print(f"   Type: {type(e).__name__}")
        session.clear()
        print("=" * 80)
        return f"Error: {str(e)}", 500


@app.route('/logout')
def logout():
    """Logout"""
    print("=" * 80)
    print("🚪 LOGOUT")
    print(f"   Client IP: {request.remote_addr}")
    
    if 'session_id' in session:
        session_id_short = session['session_id'][:20]
        print(f"   Session ID: {session_id_short}...")
        
        try:
            print(f"📡 Revoking token on backend...")
            response = requests.post(
                f"{BACKEND_FULL_URL}/api/auth/logout",
                params={'session_id': session['session_id']},
                timeout=5
            )
            print(f"   ✅ Backend response: {response.status_code}")
        except Exception as e:
            print(f"   ⚠️  Token revocation failed: {str(e)}")
        
        session.clear()
        print(f"   ✅ Session cleared")
    else:
        print(f"   ℹ️  No active session to clear")
    
    print(f"🔄 Redirecting to home page")
    print("=" * 80)
    return redirect(url_for('index'))


@app.route('/api/projects')
def api_projects():
    """API endpoint for AJAX requests"""
    print(f"📡 API: Projects requested (page: {request.args.get('page', 1)})")
    
    if 'session_id' not in session:
        print(f"   ❌ Not authenticated")
        return jsonify({'error': 'Not authenticated'}), 401
    
    try:
        response = requests.get(
            f"{BACKEND_FULL_URL}/api/projects",
            params={
                'session_id': session['session_id'],
                'page': request.args.get('page', 1),
                'per_page': request.args.get('per_page', 20)
            }
        )
        print(f"   ✅ Response: {response.status_code}")
        return jsonify(response.json())
    except Exception as e:
        print(f"   ❌ Error: {str(e)}")
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    # Use dynamic port from environment
    print("\n🎯 Starting Flask development server...")
    print(f"📍 Access at: http://0.0.0.0:{FRONTEND_PORT}")
    print(f"📍 Or at: http://systemip:{FRONTEND_PORT}")
    print(f"📍 Or at: http://localhost:{FRONTEND_PORT}")
    print("\n")
    
    app.run(debug=True, port=FRONTEND_PORT, host='0.0.0.0')
