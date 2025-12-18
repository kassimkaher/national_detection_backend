# National Document Detection API - Quick Start Guide

## 🚀 Quick Start (3 Steps)

### Step 1: Set Up Environment

```bash
# Navigate to project directory
cd /Users/devalqaasem/Documents/python/national_detaction_api

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate  # macOS/Linux
# OR
venv\Scripts\activate     # Windows

# Install dependencies (this will take a few minutes)
pip install -r requirements.txt
```

### Step 2: Configure Settings

The `.env` file has been created with default settings. Update if needed:

```bash
# Edit .env file
nano .env
```

Key settings:
- `DEVICE=cuda` (change to `cpu` if no GPU, or `mps` for Mac M1/M2)
- `MAX_FILE_SIZE_MB=10` (adjust upload size limit)
- `OCR_LANGUAGES=en,ar` (languages to support)

### Step 3: Run the API

**Option A: Development Mode (Simple)**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Option B: With Async Processing (Full Stack)**

Terminal 1 - Start Redis:
```bash
redis-server
```

Terminal 2 - Start Celery Worker:
```bash
celery -A app.tasks.celery_tasks worker --loglevel=info
```

Terminal 3 - Start API:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Option C: Using Docker (Production-like)**
```bash
cd docker
docker-compose up -d
```

---

## 📱 Testing the API

### Using cURL

**Health Check:**
```bash
curl http://localhost:8000/api/v1/health
```

**Process Document (Sync):**
```bash
curl -X POST http://localhost:8000/api/v1/process-sync \
  -F "image=@/path/to/your/document.jpg" \
  -F "language=both"
```

**Process Document (Async):**
```bash
# Submit job
curl -X POST http://localhost:8000/api/v1/process-async \
  -F "image=@/path/to/your/document.jpg" \
  -F "language=both"

# Check status (use job_id from previous response)
curl http://localhost:8000/api/v1/status/{job_id}
```

### Using Browser

Open: http://localhost:8000/docs

This provides interactive API documentation (Swagger UI) where you can:
- View all endpoints
- Test API calls directly in browser
- See request/response schemas

---

## 📊 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | API information |
| `/docs` | GET | Interactive API docs |
| `/api/v1/health` | GET | Health check |
| `/api/v1/process-sync` | POST | Synchronous processing |
| `/api/v1/process-async` | POST | Asynchronous processing |
| `/api/v1/status/{job_id}` | GET | Get async job status |

---

## 🎯 Request Parameters

**For `/process-sync` and `/process-async`:**

- `image` (required): Image file (JPG, PNG)
- `language` (optional): `"en"`, `"ar"`, or `"both"` (default: "both")
- `detect_only` (optional): `true` to skip OCR, only detect document (default: false)

---

## 📦 Response Format

```json
{
  "status": "completed",
  "detection": {
    "found": true,
    "confidence": 0.95,
    "bbox": [120, 80, 800, 600],
    "time_ms": 45.2
  },
  "ocr": {
    "text": "Extracted text here",
    "language": "ar",
    "confidence": 0.89,
    "blocks": [
      {
        "text": "Text block",
        "bbox": [130, 90, 400, 50],
        "confidence": 0.92
      }
    ],
    "time_ms": 320.5
  },
  "processing_time_ms": 450.8
}
```

---

## 🔧 Troubleshooting

### Models Not Loading

**Issue:** YOLOv8 model download fails
```bash
# Manually download model
mkdir -p weights
cd weights
wget https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov8m.pt
```

### CUDA Not Available

**Issue:** GPU not detected
```bash
# Check CUDA availability
python3 -c "import torch; print(torch.cuda.is_available())"

# If False, set DEVICE=cpu in .env
```

### Redis Connection Error

**Issue:** Cannot connect to Redis
```bash
# Install Redis (macOS)
brew install redis

# Start Redis
redis-server

# OR use Docker
docker run -d -p 6379:6379 redis:7-alpine
```

### Memory Issues

**Issue:** Out of memory during processing
- Reduce `MAX_FILE_SIZE_MB` in .env
- Reduce image resolution before upload
- Use smaller YOLO model (yolov8n.pt instead of yolov8m.pt)

---

## 🧪 Testing

Run tests:
```bash
pytest tests/ -v
```

Test specific file:
```bash
pytest tests/test_api.py -v
```

---

## 📱 Mobile Integration Example

### iOS (Swift)
```swift
func uploadDocument(image: UIImage) {
    guard let imageData = image.jpegData(compressionQuality: 0.8) else { return }
    
    let url = URL(string: "http://your-api.com/api/v1/process-sync")!
    var request = URLRequest(url: url)
    request.httpMethod = "POST"
    
    let boundary = UUID().uuidString
    request.setValue("multipart/form-data; boundary=\\(boundary)", 
                    forHTTPHeaderField: "Content-Type")
    
    var body = Data()
    body.append("--\\(boundary)\\r\\n".data(using: .utf8)!)
    body.append("Content-Disposition: form-data; name=\"image\"; filename=\"doc.jpg\"\\r\\n".data(using: .utf8)!)
    body.append("Content-Type: image/jpeg\\r\\n\\r\\n".data(using: .utf8)!)
    body.append(imageData)
    body.append("\\r\\n--\\(boundary)--\\r\\n".data(using: .utf8)!)
    
    request.httpBody = body
    
    URLSession.shared.dataTask(with: request) { data, response, error in
        // Handle response
    }.resume()
}
```

### Android (Kotlin)
```kotlin
fun uploadDocument(file: File) {
    val client = OkHttpClient()
    
    val requestBody = MultipartBody.Builder()
        .setType(MultipartBody.FORM)
        .addFormDataPart(
            "image", 
            "document.jpg",
            file.asRequestBody("image/jpeg".toMediaType())
        )
        .addFormDataPart("language", "both")
        .build()
    
    val request = Request.Builder()
        .url("http://your-api.com/api/v1/process-sync")
        .post(requestBody)
        .build()
    
    client.newCall(request).enqueue(object : Callback {
        override fun onResponse(call: Call, response: Response) {
            // Handle response
        }
        override fun onFailure(call: Call, e: IOException) {
            // Handle error
        }
    })
}
```

---

## 🎓 Next Steps

1. **Fine-tune Detection Model**: Train YOLOv8 on your specific document types
2. **Add Authentication**: Implement JWT auth for production
3. **Rate Limiting**: Add rate limiting to prevent abuse
4. **Monitoring**: Set up logging and monitoring (Prometheus, Grafana)
5. **Deploy**: Deploy to cloud (AWS, GCP, Azure) with GPU instances

---

## 📚 Additional Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [YOLOv8 Documentation](https://docs.ultralytics.com/)
- [EasyOCR Documentation](https://github.com/JaidedAI/EasyOCR)
- [Celery Documentation](https://docs.celeryq.dev/)

---

## 🤝 Support

For issues or questions:
1. Check the README.md
2. Review API documentation at `/docs`
3. Enable debug mode: set `DEBUG=True` in .env
