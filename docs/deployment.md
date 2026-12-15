# Render deployment

Use the free Python web service in Singapore with main as the branch. Select Python 3.12.12 and set OPENBLAS_NUM_THREADS=1 and MALLOC_ARENA_MAX=2. The Blueprint is render.yaml.

Build with `pip install -r requirements.txt` and start with `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`. Set the readiness route to `/_stcore/health`. No external credentials are needed. A free instance can sleep. Check the logs and wait for cold startup before diagnosing an outage. To run browser checks against a deployment set APP_URL to its HTTPS origin before running make screenshots.
