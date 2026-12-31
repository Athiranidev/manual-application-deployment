Manual Python Deployment and Rollback on Ubuntu
This guide documents the local hands-on exercise used to deploy a small FastAPI application on Ubuntu without Docker or a CI/CD pipeline.

It covers Python virtual environments, dependency installation, Uvicorn, systemd, Nginx reverse proxying, verification, troubleshooting, and a manual release rollback.
Scope: This was a local learning exercise using localhost. It did not configure a public domain, DNS, HTTPS/TLS, a production database, or a production server. The commands and paths below are examples; adjust the Linux username and project path for another machine. Do not copy local lab settings directly into production without review.

1. Lab environment
The exercise used:
- Ubuntu 26.04.1 LTS
- Python 3.14.4
- FastAPI
- Uvicorn
- systemd
- Nginx 1.28.3
- Application port: 8000
- Nginx HTTP port: 80
The sample application did not need environment variables, a database, or API secrets, so no .env file was created.
2. Create the project
Create a dedicated directory and enter it:
mkdir -p ~/DevOps/manual-python-deployment
cd ~/DevOps/manual-python-deployment
Check Python:
python3 --version
Create the FastAPI application:
nano main.py
Add:
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Python application is running"}

@app.get("/health")
def health():
    return {"status": "healthy"}
The two routes return JSON. They are API endpoints, not separate HTML pages.
3. Create and activate a virtual environment
Create an isolated Python environment:
python3 -m venv .venv
Activate it:
source .venv/bin/activate
The terminal prompt should show (.venv). Packages installed with pip now go into this environment rather than the system Python environment.
4. Define and install dependencies
Because this was a new sample project, a requirements.txt file had to be created. In a real project, check the repository or developer documentation for its dependency file and version requirements.

Create the file:
nano requirements.txt
Add:
fastapi
uvicorn
Install the dependencies:
pip install -r requirements.txt
Pip also installs the packages required by FastAPI and Uvicorn. The versions installed during this exercise were FastAPI 0.170.8 and Uvicorn 0.58.0; the requirements file itself did not pin versions.
5. Start and test Uvicorn manually
Start the application from the project directory while the virtual environment is active:
python -m uvicorn main:app --host 127.0.0.1 --port 8000
Meaning of main:app:
- main refers to main.py.
- app refers to the FastAPI() object inside that file.
Keep this terminal running. Open a second terminal and test the endpoints:
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
Expected responses:
{"message":"Python application is running"}
{"status":"healthy"}
Stop the manually started server with Ctrl+C before starting the same application on the same address and port through systemd.
6. Manage the application with systemd
Create a service file:
sudo nano /etc/systemd/system/manual-python-app.service
Use the following template. Replace <linux-user> with the account that owns the project and make sure the paths match your machine:
[Unit]
Description=Manual Python Deployment Practice
After=network.target

[Service]
User=<linux-user>
WorkingDirectory=/home/<linux-user>/DevOps/manual-python-deployment
ExecStart=/home/<linux-user>/DevOps/manual-python-deployment/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
Load the service configuration and start the application:
sudo systemctl daemon-reload
sudo systemctl start manual-python-app
Check the service:
sudo systemctl status manual-python-app
Enable automatic startup when the machine boots:
sudo systemctl enable manual-python-app
Useful systemd commands:
sudo systemctl start manual-python-app
sudo systemctl stop manual-python-app
sudo systemctl restart manual-python-app
sudo systemctl status manual-python-app
start starts the service now. enable configures it to start during boot. They do different jobs.
7. Inspect application logs
systemd collects the service's standard output and error output in the journal.

Show the latest 20 entries:
sudo journalctl -u manual-python-app -n 20 --no-pager
Follow new entries live:
sudo journalctl -u manual-python-app -f
Use logs to identify startup errors, Python tracebacks, missing dependencies, permission problems, and application request failures.
8. Install and check Nginx
Install Nginx:
sudo apt update
sudo apt install nginx
Check its version and service status:
nginx -v
sudo systemctl status nginx
Inspect enabled site configurations before adding a new one:
ls -l /etc/nginx/sites-enabled/
9. Configure Nginx as a reverse proxy
Create a site configuration:
sudo nano /etc/nginx/sites-available/manual-python-app
Add:
server {
    listen 80;
    listen [::]:80;
    server_name localhost;

    location / {
        proxy_pass http://127.0.0.1:8000;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
The IPv4 listener is listen 80;. The IPv6 listener is listen [::]:80;. Both are needed for this lab's localhost tests because localhost can resolve to either address family.

Enable the configuration with a symbolic link:
sudo ln -s /etc/nginx/sites-available/manual-python-app /etc/nginx/sites-enabled/
Test the Nginx configuration before applying it:
sudo nginx -t
Only reload after the syntax test succeeds:
sudo systemctl reload nginx
Nginx listens on port 80 and forwards matching requests to the FastAPI/Uvicorn backend at 127.0.0.1:8000.
10. Verify the complete request path
Test through Nginx rather than calling Uvicorn directly:
curl -i http://localhost/
curl -i http://localhost/health
Expected: HTTP 200 OK and the JSON responses from FastAPI.

Also test the address families if needed:
curl -4 -i http://localhost/
curl -6 -i http://localhost/
The request path is:
curl/browser -> Nginx :80 -> Uvicorn :8000 -> FastAPI route
A 200 OK alone is not enough to prove the correct application responded. Check the response body as well. During the exercise, the default Nginx welcome page was returned until the IPv6 listener was added to the application site configuration.
11. Troubleshooting exercise: HTTP 502
A 502 was simulated by stopping the Python backend while leaving Nginx running.

Stop the backend:
sudo systemctl stop manual-python-app
Send a request through Nginx:
curl -i http://localhost/health
Expected: 502 Bad Gateway, because Nginx cannot connect to the stopped upstream application.

Inspect the Nginx error log:
sudo tail -n 20 /var/log/nginx/error.log
The observed error was similar to:
connect() failed (111: Connection refused) while connecting to upstream
upstream: "http://127.0.0.1:8000/health"
This indicated that Nginx received the request but the backend was not accepting connections.

Restore the backend and verify recovery:
sudo systemctl start manual-python-app
sudo systemctl status manual-python-app
curl -i http://localhost/health
Expected after recovery: HTTP 200 OK and {"status":"healthy"}.
12. Prepare versioned releases for manual rollback
The next part of the exercise introduced separate release directories so the previous working version could be retained.

The release layout was:
manual-python-deployment/
├── main.py
├── requirements.txt
├── releases/
│   ├── v1/
│   │   ├── main.py
│   │   ├── requirements.txt
│   │   └── .venv/       # excluded from Git
│   └── v2/
│       ├── main.py
│       ├── requirements.txt
│       └── .venv/       # excluded from Git
└── current -> releases/v1
Create Version 1 by copying the working application files:
mkdir -p releases/v1
cp main.py requirements.txt releases/v1/
python3 -m venv releases/v1/.venv
releases/v1/.venv/bin/pip install -r releases/v1/requirements.txt
Create the active release link:
ln -sfnT releases/v1 current
ls -l current
Update the systemd service so it uses the current link rather than a fixed release directory. In the service file, set:
WorkingDirectory=/home/<linux-user>/DevOps/manual-python-deployment/current
ExecStart=/home/<linux-user>/DevOps/manual-python-deployment/current/.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
Then reload systemd and restart the service:
sudo systemctl daemon-reload
sudo systemctl restart manual-python-app
sudo systemctl status manual-python-app
curl -i http://localhost/health
The service now follows whichever release current points to.
13. Prepare and test Version 2
Create Version 2 without changing the active Version 1:
mkdir -p releases/v2
cp releases/v1/main.py releases/v1/requirements.txt releases/v2/
Edit releases/v2/main.py so the home endpoint identifies the new version:
@app.get("/")
def home():
    return {"message": "Python application is running", "version": "v2"}
Create its own virtual environment and install dependencies:
python3 -m venv releases/v2/.venv
releases/v2/.venv/bin/pip install -r releases/v2/requirements.txt
Check Python syntax:
releases/v2/.venv/bin/python -m py_compile releases/v2/main.py
Test Version 2 separately on port 8001, leaving Version 1 active on port 8000:
releases/v2/.venv/bin/uvicorn --app-dir releases/v2 main:app --host 127.0.0.1 --port 8001
In another terminal, test it:
curl http://127.0.0.1:8001/
Expected response includes "version":"v2". Stop this temporary test server with Ctrl+C before switching the production-style service to Version 2.
14. Deploy Version 2 through the release link
Switch the current link:
ln -sfnT releases/v2 current
readlink -f current
Restart the service:
sudo systemctl restart manual-python-app
sudo systemctl status manual-python-app
Verify through Nginx:
curl -i http://localhost/
Expected response includes:
{"message":"Python application is running","version":"v2"}
15. Troubleshooting exercise: HTTP 500
A 500 was simulated by introducing a deliberate exception in Version 2's home endpoint.

First, preserve the working Version 2 file:
cp releases/v2/main.py releases/v2/main.py.working
Temporarily add this line inside home():
raise RuntimeError("Simulated deployment failure")
Restart the service and test:
sudo systemctl restart manual-python-app
curl -i http://localhost/
Expected: HTTP 500 Internal Server Error. In this exercise, the service process remained running because the exception occurred while handling a request; it was an application-level error, not a service-start failure.

Inspect the application journal:
sudo journalctl -u manual-python-app -n 30 --no-pager
The observed root cause was:
RuntimeError: Simulated deployment failure
16. Manually roll back to Version 1
Switch the active link back to the previous working release:
ln -sfnT releases/v1 current
readlink -f current
Confirm that it points to releases/v1, then restart the service:
sudo systemctl restart manual-python-app
sudo systemctl status manual-python-app
Verify recovery through Nginx:
curl -i http://localhost/
curl -i http://localhost/health
Expected: HTTP 200 OK, with the Version 1 home response and healthy health-check response.

The exercise successfully restored Version 1 after Version 2 produced an HTTP 500.

Restore Version 2's saved source file so the release directory is not left with the intentional test bug:
cp releases/v2/main.py.working releases/v2/main.py
releases/v2/.venv/bin/python -m py_compile releases/v2/main.py
The final active release in this lab is Version 1:
readlink -f current
17. Git hygiene
A .gitignore was used to avoid committing virtual environments, Python cache files, the active symlink, environment files, and the temporary working backup. A suitable starting point is:
.venv/
releases/*/.venv/
__pycache__/
*.py[cod]
.env
.env.*
!.env.example
*.working
/current
Review the staged files before committing:
git status
Then commit and push to the intended repository:
git add .
git commit -m "docs: add manual Python deployment guide"
git push
Never commit real credentials, production .env files, private keys, or virtual environments.
18. Key commands quick reference
Purpose	Command
Start service	sudo systemctl start manual-python-app
Stop service	sudo systemctl stop manual-python-app
Restart service	sudo systemctl restart manual-python-app
Check service	sudo systemctl status manual-python-app
Enable at boot	sudo systemctl enable manual-python-app
View app logs	sudo journalctl -u manual-python-app -n 50 --no-pager
Follow app logs	sudo journalctl -u manual-python-app -f
Test Nginx config	sudo nginx -t
Reload Nginx	sudo systemctl reload nginx
View Nginx errors	sudo tail -n 50 /var/log/nginx/error.log
Check active release	readlink -f current
Switch to Version 1	ln -sfnT releases/v1 current
Switch to Version 2	ln -sfnT releases/v2 current
19. What this exercise demonstrated
- A Python application can be started manually with Uvicorn and then managed by systemd.
- systemd can start a service at boot when it is enabled.
- Nginx can act as a reverse proxy in front of a local Uvicorn backend.
- Application logs and Nginx error logs help identify different classes of failure.
- HTTP 502 can occur when Nginx cannot connect to its upstream backend.
- HTTP 500 can occur when the backend application raises an exception while handling a request.
- Separate release directories and a current symbolic link allow a manual switch between versions.
- A previous application release can be restored by switching the link and restarting the service.
20. Limitations and production considerations
This was a learning exercise, not a production deployment template. Before using a similar pattern in a real environment:
- Follow the application's required Python version and pinned dependency/lock-file process.
- Use the company's approved service account, ownership, permissions, secrets management, and deployment paths.
- Protect and back up persistent data separately; switching code releases does not roll back database schema changes or user data.
- Validate database migrations and backward compatibility before deployment.
- Add meaningful health checks and deployment verification, not just a process-status check.
- Plan for service interruption during restart; this exercise did not implement zero-downtime deployment.
- Configure a real domain, firewall rules, DNS, TLS certificates, and monitoring only in an authorized environment.
- Review Nginx and systemd security settings with the operations team before production use.