# National Document Detection API

AI-powered backend for document detection and OCR supporting English and Arabic text extraction using PyTorch, YOLOv8, and EasyOCR.

## Features

- 📄 **Document Detection**: YOLOv8-based boundary detection for documents in images
- 🔍 **Bilingual OCR**: English and Arabic text extraction with EasyOCR
- ⚡ **Dual Processing Modes**: Synchronous for quick responses, asynchronous for large files
- 🚀 **GPU Acceleration**: PyTorch-based inference with CUDA support
- 📱 **Mobile-Friendly**: Optimized for mobile client uploads via REST API
- 🔄 **Queue-Based Processing**: Celery + Redis for scalable async processing
- 🐳 **Docker Ready**: Containerized deployment with GPU support

## Tech Stack

- **Framework**: FastAPI (async, high-performance)
- **Detection**: YOLOv8 (Ultralytics)
- **OCR**: EasyOCR (PyTorch-based)
- **Task Queue**: Celery + Redis
- **Deep Learning**: PyTorch 2.1+ with CUDA

## Quick Start

### 1. Installation

```bash
# Clone the repository
git clone <repository-url>
cd national_detaction_api

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env with your settings
nano .env
```

### 3. Download Models

```bash
# Create weights directory
mkdir -p weights

# YOLOv8 will auto-download on first run
# Or manually download and place in weights/
```

### 4. Run the API

**Development Mode:**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**With Celery Workers (Async Processing):**
```bash
# Terminal 1: Start Redis
redis-server

# Terminal 2: Start Celery worker
celery -A app.tasks.celery_tasks worker --loglevel=info

# Terminal 3: Start FastAPI
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Using Docker:**
```bash
docker-compose up -d
```

## API Endpoints

### Synchronous Processing (Quick Response)

```bash
POST /api/v1/process-sync
Content-Type: multipart/form-data

Parameters:
- image: file (required) - Document image
- language: string (optional) - "en", "ar", or "both" (default: "both")
- detect_only: boolean (optional) - Only detect, skip OCR (default: false)
```

**Example:**
```bash
curl -X POST http://localhost:8000/api/v1/process-sync \
  -F "image=@document.jpg" \
  -F "language=both"
```

**Response:**
```json
{
  "status": "completed",
  "detection": {
    "confidence": 0.95,
    "bbox": [120, 80, 800, 600],
    "found": true
  },
  "ocr": {
    "text": "Detected text here...",
    "language": "ar",
    "confidence": 0.89,
    "blocks": [
      {
        "text": "Block 1",
        "bbox": [130, 90, 400, 150],
        "confidence": 0.92
      }
    ]
  },
  "processing_time_ms": 450
}
```

### Asynchronous Processing (Large Files)

**Submit Job:**
```bash
POST /api/v1/process-async
Content-Type: multipart/form-data

Parameters: (same as sync)
```

**Response:**
```json
{
  "job_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "processing",
  "status_url": "/api/v1/status/123e4567-e89b-12d3-a456-426614174000"
}
```

**Check Status:**
```bash
GET /api/v1/status/{job_id}
```

**Response:**
```json
{
  "job_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "completed",
  "result": { /* same as sync response */ },
  "created_at": "2025-12-18T10:30:00Z",
  "completed_at": "2025-12-18T10:30:02Z"
}
```

### Health Check

```bash
GET /health
```

## Project Structure

```
national_detaction_api/
├── app/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py          # API endpoints
│   ├── models/
│   │   ├── __init__.py
│   │   ├── detection.py       # YOLOv8 wrapper
│   │   └── ocr.py             # EasyOCR wrapper
│   ├── tasks/
│   │   ├── __init__.py
│   │   └── celery_tasks.py    # Async tasks
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py          # Configuration
│   │   └── pipeline.py        # Processing pipeline
│   └── schemas/
│       ├── __init__.py
│       ├── requests.py        # Request models
│       └── responses.py       # Response models
├── weights/                    # Model weights
├── docker/
│   ├── Dockerfile
│   └── docker-compose.yml
├── tests/
├── requirements.txt
└── README.md
```

## Configuration

Key environment variables in `.env`:

- `DEVICE`: `cuda`, `cpu`, or `mps` (for Apple Silicon)
- `YOLO_MODEL_PATH`: Path to YOLOv8 weights
- `YOLO_CONFIDENCE_THRESHOLD`: Detection confidence (0.0-1.0)
- `OCR_LANGUAGES`: Comma-separated language codes
- `MAX_FILE_SIZE_MB`: Maximum upload size

## Performance

Typical processing times (NVIDIA T4 GPU):

- Document Detection: 20-50ms
- OCR (per document): 100-500ms
- Total Pipeline: <1s for standard documents

## Mobile Client Integration

**iOS (Swift):**
```swift
let url = URL(string: "http://your-api.com/api/v1/process-sync")!
var request = URLRequest(url: url)
request.httpMethod = "POST"

let boundary = UUID().uuidString
request.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")

var data = Data()
// Add image data to multipart body
// ... (standard multipart implementation)

URLSession.shared.dataTask(with: request) { data, response, error in
    // Handle response
}.resume()
```

**Android (Kotlin):**
```kotlin
val client = OkHttpClient()
val requestBody = MultipartBody.Builder()
    .setType(MultipartBody.FORM)
    .addFormDataPart("image", "document.jpg",
        file.asRequestBody("image/jpeg".toMediaType()))
    .addFormDataPart("language", "both")
    .build()

val request = Request.Builder()
    .url("http://your-api.com/api/v1/process-sync")
    .post(requestBody)
    .build()

client.newCall(request).enqueue(/* callback */)
```

## Development

**Run Tests:**
```bash
pytest tests/ -v
```

**Format Code:**
```bash
black app/
isort app/
```

**Type Checking:**
```bash
mypy app/
```

## Deployment

### Docker with GPU

```bash
docker-compose -f docker/docker-compose.yml up -d
```

### Production Considerations

1. **Use Gunicorn with Uvicorn workers:**
   ```bash
   gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker
   ```

2. **Set up NGINX reverse proxy**
3. **Enable rate limiting**
4. **Configure proper logging**
5. **Set up monitoring (Prometheus, Grafana)**
6. **Use managed Redis (AWS ElastiCache, etc.)**

## License

[Your License]

## Support

For issues and questions, please open a GitHub issue.
