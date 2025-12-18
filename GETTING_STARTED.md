# 🚀 Getting Started Checklist

Follow these steps to get your AI document detection and OCR backend running!

---

## ✅ Step 1: Verify Installation

### Check Python Version
```bash
python3 --version
# Should be Python 3.10 or higher
```

### Navigate to Project
```bash
cd /Users/devalqaasem/Documents/python/national_detaction_api
```

### Verify Project Structure
```bash
ls -la
# You should see: app/, docker/, tests/, weights/, requirements.txt, etc.
```

---

## ✅ Step 2: Set Up Python Environment

### Create Virtual Environment
```bash
python3 -m venv venv
```

### Activate Virtual Environment
```bash
# macOS/Linux
source venv/bin/activate

# Windows
venv\Scripts\activate

# You should see (venv) in your terminal prompt
```

### Upgrade pip
```bash
pip install --upgrade pip
```

---

## ✅ Step 3: Install Dependencies

### Install All Packages (This will take 5-10 minutes)
```bash
pip install -r requirements.txt
```

**Expected output:**
- Installing torch (~2GB download)
- Installing ultralytics (YOLOv8)
- Installing easyocr
- Installing fastapi and dependencies
- Total: ~3-4GB of packages

### Verify Installation
```bash
python3 -c "import torch; print('PyTorch:', torch.__version__)"
python3 -c "import fastapi; print('FastAPI installed')"
python3 -c "import easyocr; print('EasyOCR installed')"
python3 -c "import ultralytics; print('Ultralytics installed')"
```

---

## ✅ Step 4: Configure Environment

### Review Configuration
```bash
cat .env
```

### Key Settings to Check/Update:

**Device Configuration:**
```bash
# For NVIDIA GPU
DEVICE=cuda

# For Mac M1/M2
DEVICE=mps

# For CPU only
DEVICE=cpu
```

**Check GPU Availability (if applicable):**
```bash
python3 -c "import torch; print('CUDA available:', torch.cuda.is_available())"
python3 -c "import torch; print('MPS available:', torch.backends.mps.is_available())"
```

---

## ✅ Step 5: Quick Test Run

### Start the API (Simple Mode)
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Expected output:**
```
INFO:     Will watch for changes in these directories: [...]
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
INFO:     Started reloader process [...]
INFO:     Started server process [...]
INFO:     Waiting for application startup.
INFO:     Loading YOLOv8 model from ./weights/yolov8m.pt
INFO:     Model not found, downloading YOLOv8m pretrained weights...
INFO:     Loading EasyOCR reader for languages: ['en', 'ar']
INFO:     Models loaded successfully
INFO:     Application startup complete.
```

**First Run Note:** Models will auto-download:
- YOLOv8m: ~50MB
- EasyOCR English: ~100MB
- EasyOCR Arabic: ~100MB
- Total: ~250MB (one-time download)

### Test Health Endpoint

**In a new terminal:**
```bash
curl http://localhost:8000/api/v1/health
```

**Expected response:**
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "models_loaded": {
    "detector": true,
    "ocr": true
  }
}
```

### Open Interactive Docs

Open in browser: http://localhost:8000/docs

You should see:
- ✅ Swagger UI interface
- ✅ List of all endpoints
- ✅ "Try it out" buttons

---

## ✅ Step 6: Test with Sample Image

### Prepare a Test Image
```bash
# Option 1: Use your own document image
# Place it in the project root as test_doc.jpg

# Option 2: Download a sample
curl -o test_doc.jpg https://via.placeholder.com/800x600.jpg
```

### Test Synchronous Processing
```bash
curl -X POST http://localhost:8000/api/v1/process-sync \
  -F "image=@test_doc.jpg" \
  -F "language=both" \
  | jq .
```

**Expected response structure:**
```json
{
  "status": "completed",
  "detection": {
    "found": true,
    "confidence": 0.XX,
    "bbox": [x, y, w, h],
    "time_ms": XX
  },
  "ocr": {
    "text": "...",
    "language": "en",
    "confidence": 0.XX,
    "blocks": [...],
    "time_ms": XXX
  },
  "processing_time_ms": XXX
}
```

---

## ✅ Step 7: Set Up Async Processing (Optional)

### Install Redis (if not already installed)

**macOS:**
```bash
brew install redis
```

**Ubuntu/Debian:**
```bash
sudo apt-get install redis-server
```

**Docker:**
```bash
docker run -d -p 6379:6379 redis:7-alpine
```

### Start Redis
```bash
redis-server
```

**Verify Redis is running:**
```bash
redis-cli ping
# Should return: PONG
```

### Start Celery Worker

**In a new terminal:**
```bash
cd /Users/devalqaasem/Documents/python/national_detaction_api
source venv/bin/activate
celery -A app.tasks.celery_tasks worker --loglevel=info
```

**Expected output:**
```
-------------- celery@hostname v5.3.4
---- **** -----
--- * ***  * -- Darwin-XX.X.X
-- * - **** ---
- ** ---------- [config]
- ** ---------- .> app:         document_processing:0x...
- ** ---------- .> transport:   redis://localhost:6379/0
- ** ---------- .> results:     redis://localhost:6379/0
- *** --- * --- .> concurrency: 8 (prefork)
-- ******* ---- .> task events: OFF

[tasks]
  . process_document_task
  . cleanup_old_jobs

[INFO] Connected to redis://localhost:6379/0
[INFO] mingle: searching for neighbors
[INFO] mingle: all alone
[INFO] celery@hostname ready.
```

### Test Async Processing
```bash
# Submit async job
curl -X POST http://localhost:8000/api/v1/process-async \
  -F "image=@test_doc.jpg" \
  -F "language=both" \
  | jq .

# Note the job_id from response

# Check status
curl http://localhost:8000/api/v1/status/{job_id} | jq .
```

---

## ✅ Step 8: Run with Docker (Optional)

### Prerequisites
- Docker installed
- Docker Compose installed
- NVIDIA Docker (for GPU support)

### Build and Run
```bash
cd /Users/devalqaasem/Documents/python/national_detaction_api/docker
docker-compose up -d
```

**This starts:**
- ✅ Redis
- ✅ FastAPI API (port 8000)
- ✅ Celery Worker (with GPU)
- ✅ Celery Beat (scheduled tasks)

### Verify Docker Services
```bash
docker-compose ps
```

**Expected output:**
```
NAME                           STATUS    PORTS
national_detection_api         Up        0.0.0.0:8000->8000/tcp
national_detection_celery_worker  Up     
national_detection_celery_beat    Up     
national_detection_redis       Up        0.0.0.0:6379->6379/tcp
```

### Test Docker Deployment
```bash
curl http://localhost:8000/api/v1/health
```

### Stop Docker Services
```bash
docker-compose down
```

---

## ✅ Troubleshooting

### Issue: CUDA Not Available

**Symptom:**
```
torch.cuda.is_available() returns False
```

**Solutions:**
1. Check NVIDIA drivers: `nvidia-smi`
2. Reinstall PyTorch with CUDA:
   ```bash
   pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118
   ```
3. Or set `DEVICE=cpu` in .env

---

### Issue: Models Taking Too Long to Download

**Symptom:**
Startup hangs on "Loading models..."

**Solutions:**
1. Check internet connection
2. Manually download models:
   ```bash
   cd weights
   wget https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov8m.pt
   ```
3. Check disk space: `df -h`

---

### Issue: Port Already in Use

**Symptom:**
```
Error: [Errno 48] Address already in use
```

**Solutions:**
1. Check what's using port 8000:
   ```bash
   lsof -i :8000
   ```
2. Kill the process or use different port:
   ```bash
   uvicorn app.main:app --port 8001
   ```

---

### Issue: Import Errors

**Symptom:**
```
ModuleNotFoundError: No module named 'app'
```

**Solutions:**
1. Ensure you're in project root:
   ```bash
   pwd
   # Should be: /Users/devalqaasem/Documents/python/national_detaction_api
   ```
2. Activate virtual environment:
   ```bash
   source venv/bin/activate
   ```
3. Reinstall dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

### Issue: Out of Memory

**Symptom:**
```
RuntimeError: CUDA out of memory
```

**Solutions:**
1. Use smaller model:
   ```bash
   # Edit .env
   YOLO_MODEL_PATH=./weights/yolov8n.pt
   ```
2. Reduce max file size:
   ```bash
   MAX_FILE_SIZE_MB=5
   ```
3. Switch to CPU:
   ```bash
   DEVICE=cpu
   ```

---

## ✅ Verification Checklist

Before moving to production, verify:

- [ ] Python 3.10+ installed
- [ ] Virtual environment created and activated
- [ ] All dependencies installed (pip list shows ~50+ packages)
- [ ] GPU detected (if using CUDA) or CPU mode set
- [ ] Models downloaded successfully
- [ ] API starts without errors
- [ ] Health check returns "healthy"
- [ ] Can process test image
- [ ] Interactive docs accessible at /docs
- [ ] Redis running (for async processing)
- [ ] Celery worker running (for async processing)
- [ ] Docker containers running (if using Docker)

---

## 🎉 Success Indicators

You're ready when you see:

1. **Terminal shows:**
   ```
   INFO: Application startup complete.
   INFO: Uvicorn running on http://0.0.0.0:8000
   ```

2. **Health check returns:**
   ```json
   {"status": "healthy", "models_loaded": {"detector": true, "ocr": true}}
   ```

3. **Docs page loads:**
   http://localhost:8000/docs shows full API interface

4. **Test processing works:**
   Upload test image and receive detection + OCR results

---

## 📚 Next Steps

Once everything is working:

1. **Read full documentation:**
   - [README.md](README.md) - Complete guide
   - [QUICKSTART.md](QUICKSTART.md) - Quick start guide
   - [ARCHITECTURE.md](ARCHITECTURE.md) - System architecture
   - [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) - Implementation details

2. **Test with real documents:**
   - Try different document types
   - Test English and Arabic text
   - Adjust confidence thresholds

3. **Optimize for your use case:**
   - Fine-tune YOLOv8 on your documents
   - Adjust file size limits
   - Configure CORS for your mobile app

4. **Deploy to production:**
   - Set up on cloud (AWS, GCP, Azure)
   - Enable HTTPS
   - Add authentication
   - Set up monitoring

---

## 🆘 Getting Help

If you encounter issues:

1. Check logs: `tail -f logs/app.log` (if logging to file)
2. Enable debug mode: `DEBUG=True` in .env
3. Check the troubleshooting section above
4. Review API docs at /docs
5. Inspect error messages in terminal

---

**Happy coding! 🚀**

Your AI-powered document detection and OCR backend is ready to use!
