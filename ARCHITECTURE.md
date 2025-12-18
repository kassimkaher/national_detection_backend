# System Architecture

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Mobile Client                            │
│                    (iOS / Android / Web)                        │
│                                                                 │
│  • Capture document image                                       │
│  • Compress & resize                                           │
│  • HTTP POST multipart/form-data                               │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     │ HTTPS
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Load Balancer (NGINX)                       │
│                  (Optional - for production)                    │
└────────────────────┬────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI Application                         │
│                      (Port 8000)                                │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  API Routes                                              │  │
│  │  • POST /api/v1/process-sync    (Immediate)            │  │
│  │  • POST /api/v1/process-async   (Queue)                │  │
│  │  • GET  /api/v1/status/{id}     (Poll)                 │  │
│  │  • GET  /api/v1/health          (Health)               │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Request Validation (Pydantic)                           │  │
│  │  • File size check                                       │  │
│  │  • File type validation                                  │  │
│  │  • Parameter validation                                  │  │
│  └──────────────────────────────────────────────────────────┘  │
└────────────┬──────────────────────────┬─────────────────────────┘
             │                          │
             │ Sync Path                │ Async Path
             │                          │
             ▼                          ▼
┌─────────────────────────┐  ┌──────────────────────────────────┐
│  Processing Pipeline    │  │    Celery Task Queue             │
│  (In-process)          │  │    (Redis Broker)                │
│                        │  │                                  │
│  Load image           │  │  • Job submission                │
│  ↓                    │  │  • Job tracking                  │
│  Detect document      │  │  • Priority queues               │
│  ↓                    │  │  • Retry logic                   │
│  Crop document        │  │                                  │
│  ↓                    │  └────────────┬─────────────────────┘
│  Perform OCR          │               │
│  ↓                    │               │
│  Return result        │               ▼
└─────────────────────────┘  ┌──────────────────────────────────┐
                            │   Celery Workers (GPU)            │
                            │   (Multiple instances)            │
                            │                                   │
                            │  ┌────────────────────────────┐   │
                            │  │  Processing Pipeline       │   │
                            │  │  (Same as sync)           │   │
                            │  └────────────────────────────┘   │
                            │                                   │
                            │  Store result in Redis            │
                            └───────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                      AI Models (GPU/CPU)                         │
│                                                                 │
│  ┌──────────────────────┐      ┌──────────────────────┐        │
│  │   YOLOv8             │      │   EasyOCR            │        │
│  │   Document Detector  │      │   Text Recognition   │        │
│  │                      │      │                      │        │
│  │  • Load once/worker  │      │  • English support   │        │
│  │  • GPU accelerated   │      │  • Arabic support    │        │
│  │  • Bbox extraction   │      │  • GPU accelerated   │        │
│  │  • Confidence scores │      │  • Block detection   │        │
│  └──────────────────────┘      └──────────────────────┘        │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                    Data Storage & Cache                          │
│                                                                 │
│  ┌──────────────────────┐      ┌──────────────────────┐        │
│  │   Redis              │      │   Temporary Files    │        │
│  │   (Port 6379)        │      │   (/tmp/uploads)     │        │
│  │                      │      │                      │        │
│  │  • Task queue        │      │  • Uploaded images   │        │
│  │  • Job status        │      │  • Auto-cleanup      │        │
│  │  • Results cache     │      │  • Size limits       │        │
│  └──────────────────────┘      └──────────────────────┘        │
└─────────────────────────────────────────────────────────────────┘
```

---

## Processing Flow

### Synchronous Processing (Fast Path)

```
Mobile App
    │
    │ 1. Upload image
    ▼
FastAPI Endpoint
    │
    │ 2. Validate & save
    ▼
Pipeline
    │
    ├─ 3a. Load image
    │
    ├─ 3b. YOLOv8 Detection (20-50ms)
    │      └─ Find document boundaries
    │
    ├─ 3c. Crop document region
    │
    ├─ 3d. EasyOCR Recognition (100-500ms)
    │      └─ Extract text blocks
    │
    └─ 3e. Format response
    │
    │ 4. Return JSON result
    ▼
Mobile App
    │
    └─ Display results
```

### Asynchronous Processing (Queue Path)

```
Mobile App
    │
    │ 1. Upload image
    ▼
FastAPI Endpoint
    │
    ├─ 2. Validate & save
    ├─ 3. Generate job_id
    ├─ 4. Submit to Celery
    │
    │ 5. Return job_id immediately
    ▼
Mobile App
    │
    └─ Start polling status
    
    ┌─────────────────────────────────────┐
    │  Background Processing              │
    │                                     │
    │  Celery Worker                      │
    │      │                              │
    │      ├─ Pick job from queue         │
    │      ├─ Load image                  │
    │      ├─ YOLOv8 Detection           │
    │      ├─ Crop document               │
    │      ├─ EasyOCR Recognition         │
    │      └─ Store result in Redis       │
    │                                     │
    └─────────────────────────────────────┘

Mobile App (Polling)
    │
    │ 6. GET /status/{job_id}
    ▼
FastAPI Endpoint
    │
    ├─ Query Redis
    │
    │ 7. Return status + result
    ▼
Mobile App
    │
    └─ Display results
```

---

## Data Flow

### Request Data Flow

```
Image File (Client)
    │
    │ HTTP POST multipart/form-data
    ▼
FastAPI (app/api/routes.py)
    │
    ├─ Validate file type & size
    ├─ Stream to temp file
    │
    ▼
Temp Storage (/tmp/uploads)
    │
    └─ {uuid}.jpg
    
Processing Pipeline (app/core/pipeline.py)
    │
    ├─ Load image (OpenCV)
    │   └─ numpy.ndarray (H, W, 3)
    │
    ├─ Detection (app/models/detection.py)
    │   │
    │   └─ YOLOv8.predict()
    │       └─ bbox: [x, y, w, h]
    │           confidence: 0.95
    │
    ├─ Crop image
    │   └─ document_crop = image[y:y+h, x:x+w]
    │
    └─ OCR (app/models/ocr.py)
        │
        └─ EasyOCR.readtext()
            └─ text: "extracted text"
                blocks: [{text, bbox, confidence}, ...]
                language: "ar"
```

### Response Data Flow

```
Processing Result (Dict)
    │
    │ {
    │   "status": "completed",
    │   "detection": {...},
    │   "ocr": {...}
    │ }
    │
    ▼
Pydantic Validation (app/schemas/responses.py)
    │
    └─ ProcessResponse model
    
    ▼
FastAPI Serialization
    │
    └─ JSON response
    
    ▼
HTTP Response
    │
    └─ Status: 200
        Content-Type: application/json
        Body: {...}
    
    ▼
Mobile Client
```

---

## Scaling Strategy

### Horizontal Scaling

```
                    Load Balancer
                         │
        ┌────────────────┼────────────────┐
        │                │                │
        ▼                ▼                ▼
    FastAPI-1       FastAPI-2       FastAPI-3
    (8000)          (8001)          (8002)
        │                │                │
        └────────────────┼────────────────┘
                         │
                         ▼
                    Redis Queue
                         │
        ┌────────────────┼────────────────┐
        │                │                │
        ▼                ▼                ▼
    Worker-1        Worker-2        Worker-3
    (GPU 1)         (GPU 2)         (GPU 3)
```

### Resource Allocation

```
┌─────────────────────────────────────────┐
│  Server Resources                       │
├─────────────────────────────────────────┤
│                                         │
│  FastAPI Instances (CPU-focused)        │
│  ├─ Memory: 2GB each                    │
│  ├─ CPU: 2 cores each                   │
│  └─ Count: Scale based on request rate  │
│                                         │
│  Celery Workers (GPU-focused)           │
│  ├─ Memory: 8GB each                    │
│  ├─ GPU: 4-8GB VRAM each                │
│  ├─ CPU: 4 cores each                   │
│  └─ Count: Scale based on queue depth   │
│                                         │
│  Redis                                  │
│  ├─ Memory: 4GB                         │
│  └─ CPU: 2 cores                        │
│                                         │
└─────────────────────────────────────────┘
```

---

## Deployment Topology

### Development

```
┌──────────────────────────────┐
│  Developer Machine           │
│                              │
│  ┌────────────────────────┐  │
│  │  FastAPI (8000)        │  │
│  │  ├─ Hot reload         │  │
│  │  └─ Debug mode         │  │
│  └────────────────────────┘  │
│                              │
│  ┌────────────────────────┐  │
│  │  Redis (6379)          │  │
│  │  └─ Local instance     │  │
│  └────────────────────────┘  │
│                              │
│  ┌────────────────────────┐  │
│  │  Celery Worker         │  │
│  │  └─ CPU/GPU            │  │
│  └────────────────────────┘  │
└──────────────────────────────┘
```

### Production (AWS Example)

```
┌────────────────────────────────────────────────────────────┐
│  AWS Cloud                                                 │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  Application Load Balancer (ALB)                     │ │
│  │  ├─ HTTPS termination                                │ │
│  │  ├─ Health checks                                    │ │
│  │  └─ Path routing                                     │ │
│  └────────────────────┬─────────────────────────────────┘ │
│                       │                                    │
│  ┌────────────────────┴─────────────────────────────────┐ │
│  │  Auto Scaling Group (FastAPI)                       │ │
│  │  ├─ EC2 t3.medium instances                         │ │
│  │  ├─ Scale: 2-10 instances                           │ │
│  │  └─ Target: 70% CPU                                 │ │
│  └────────────────────┬─────────────────────────────────┘ │
│                       │                                    │
│  ┌────────────────────┴─────────────────────────────────┐ │
│  │  ElastiCache (Redis)                                │ │
│  │  ├─ cache.m5.large                                  │ │
│  │  └─ Multi-AZ                                        │ │
│  └────────────────────┬─────────────────────────────────┘ │
│                       │                                    │
│  ┌────────────────────┴─────────────────────────────────┐ │
│  │  EC2 Instances (Celery Workers)                     │ │
│  │  ├─ p3.2xlarge (V100 GPU)                           │ │
│  │  ├─ Count: 2-5 instances                            │ │
│  │  └─ Auto-scaling on queue depth                     │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  S3 Bucket (Optional)                                │ │
│  │  └─ Model weights storage                            │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  CloudWatch                                          │ │
│  │  ├─ Logs                                             │ │
│  │  ├─ Metrics                                          │ │
│  │  └─ Alarms                                           │ │
│  └──────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────┘
```

---

## Security Architecture

```
┌─────────────────────────────────────────────────────────┐
│  Security Layers                                        │
│                                                         │
│  Layer 1: Network                                       │
│  ├─ HTTPS only (TLS 1.3)                               │
│  ├─ Rate limiting (per IP)                             │
│  └─ DDoS protection (CloudFlare/AWS Shield)            │
│                                                         │
│  Layer 2: Application                                   │
│  ├─ CORS configuration                                 │
│  ├─ JWT authentication (optional)                      │
│  ├─ API key validation                                 │
│  └─ Request size limits                                │
│                                                         │
│  Layer 3: Input Validation                              │
│  ├─ File type whitelist                                │
│  ├─ File size limits                                   │
│  ├─ Content-Type verification                          │
│  └─ Pydantic schema validation                         │
│                                                         │
│  Layer 4: Processing                                    │
│  ├─ Sandboxed temp directory                           │
│  ├─ Automatic file cleanup                             │
│  ├─ Memory limits per request                          │
│  └─ Timeout enforcement                                │
│                                                         │
│  Layer 5: Monitoring                                    │
│  ├─ Request logging                                    │
│  ├─ Error tracking                                     │
│  ├─ Performance metrics                                │
│  └─ Security alerts                                    │
└─────────────────────────────────────────────────────────┘
```

This architecture provides a robust, scalable, and production-ready system for document detection and OCR!
