from flask import Flask, request, jsonify
import redis
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import numpy as np
import os
import json
from datetime import datetime

app = Flask(__name__)

# Конфигурация Redis
REDIS_HOST = os.getenv('REDIS_HOST', 'redis-master.default.svc.cluster.local')
REDIS_PORT = int(os.getenv('REDIS_PORT', '6379'))

# Конфигурация Qdrant
QDRANT_HOST = os.getenv('QDRANT_HOST', 'qdrant.default.svc.cluster.local')
QDRANT_PORT = int(os.getenv('QDRANT_PORT', '6333'))

# Инициализация клиентов
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
qdrant_client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)

# Название коллекции в Qdrant
COLLECTION_NAME = "documents"
VECTOR_SIZE = 128

def init_qdrant_collection():
    """Инициализация коллекции в Qdrant"""
    try:
        collections = qdrant_client.get_collections().collections
        collection_names = [c.name for c in collections]
        
        if COLLECTION_NAME not in collection_names:
            qdrant_client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE)
            )
            print(f"Collection '{COLLECTION_NAME}' created successfully")
        else:
            print(f"Collection '{COLLECTION_NAME}' already exists")
    except Exception as e:
        print(f"Error initializing Qdrant collection: {e}")

# Инициализация при запуске
init_qdrant_collection()

@app.route('/')
def home():
    """Главная страница с информацией о API"""
    return jsonify({
        'status': 'running',
        'message': 'Flask App with Redis and Qdrant',
        'endpoints': {
            '/': 'Home page',
            '/health': 'Health check',
            '/cache/set': 'POST - Set cache value',
            '/cache/get/<key>': 'GET - Get cache value',
            '/cache/stats': 'GET - Redis cache statistics',
            '/vector/add': 'POST - Add document vector',
            '/vector/search': 'POST - Search similar vectors',
            '/vector/count': 'GET - Get documents count'
        }
    })

@app.route('/health')
def health():
    """Проверка здоровья сервисов"""
    redis_status = 'ok'
    qdrant_status = 'ok'
    
    try:
        redis_client.ping()
    except Exception as e:
        redis_status = f'error: {str(e)}'
    
    try:
        qdrant_client.get_collections()
    except Exception as e:
        qdrant_status = f'error: {str(e)}'
    
    return jsonify({
        'redis': redis_status,
        'qdrant': qdrant_status,
        'overall': 'ok' if redis_status == 'ok' and qdrant_status == 'ok' else 'degraded'
    })

@app.route('/cache/set', methods=['POST'])
def cache_set():
    """Установить значение в кеш"""
    data = request.get_json()
    
    if not data or 'key' not in data or 'value' not in data:
        return jsonify({'error': 'key and value are required'}), 400
    
    key = data['key']
    value = data['value']
    ttl = data.get('ttl', None) 
    
    try:
        if ttl:
            redis_client.setex(key, ttl, json.dumps(value))
        else:
            redis_client.set(key, json.dumps(value))
        
        return jsonify({
            'status': 'success',
            'key': key,
            'ttl': ttl
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/cache/get/<key>')
def cache_get(key):
    """Получить значение из кеша"""
    try:
        value = redis_client.get(key)
        
        if value is None:
            return jsonify({
                'status': 'miss',
                'key': key,
                'value': None
            })
        
        return jsonify({
            'status': 'hit',
            'key': key,
            'value': json.loads(value),
            'ttl': redis_client.ttl(key)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/cache/stats')
def cache_stats():
    """Получить статистику Redis"""
    try:
        info = redis_client.info()
        return jsonify({
            'connected_clients': info.get('connected_clients'),
            'used_memory_human': info.get('used_memory_human'),
            'total_commands_processed': info.get('total_commands_processed'),
            'keyspace_hits': info.get('keyspace_hits', 0),
            'keyspace_misses': info.get('keyspace_misses', 0),
            'uptime_in_seconds': info.get('uptime_in_seconds')
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/vector/add', methods=['POST'])
def vector_add():
    """Добавить документ с вектором"""
    data = request.get_json()
    
    if not data or 'id' not in data or 'text' not in data:
        return jsonify({'error': 'id and text are required'}), 400
    
    doc_id = data['id']
    text = data['text']
    metadata = data.get('metadata', {})
    
    # Генерация случайного вектора (в реальном приложении здесь был бы embedding model)
    vector = np.random.rand(VECTOR_SIZE).tolist()
    
    try:
        qdrant_client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                PointStruct(
                    id=doc_id,
                    vector=vector,
                    payload={
                        'text': text,
                        'metadata': metadata,
                        'created_at': datetime.now().isoformat()
                    }
                )
            ]
        )
        
        return jsonify({
            'status': 'success',
            'id': doc_id,
            'text': text,
            'vector_size': VECTOR_SIZE
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/vector/search', methods=['POST'])
def vector_search():
    """Поиск похожих векторов"""
    data = request.get_json()
    
    if not data or 'query' not in data:
        return jsonify({'error': 'query is required'}), 400
    
    query = data['query']
    limit = data.get('limit', 5)
    
    query_vector = np.random.rand(VECTOR_SIZE).tolist()
    
    try:
        search_result = qdrant_client.search(
            collection_name=COLLECTION_NAME,
            query_vector=query_vector,
            limit=limit
        )
        
        results = []
        for hit in search_result:
            results.append({
                'id': hit.id,
                'score': hit.score,
                'text': hit.payload.get('text'),
                'metadata': hit.payload.get('metadata'),
                'created_at': hit.payload.get('created_at')
            })
        
        return jsonify({
            'query': query,
            'results': results,
            'count': len(results)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/vector/count')
def vector_count():
    """Получить количество документов в коллекции"""
    try:
        collection_info = qdrant_client.get_collection(COLLECTION_NAME)
        return jsonify({
            'collection': COLLECTION_NAME,
            'points_count': collection_info.points_count,
            'vectors_config': {
                'size': VECTOR_SIZE,
                'distance': 'COSINE'
            }
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/vector/get/<int:doc_id>')
def vector_get(doc_id):
    """Получить документ по ID"""
    try:
        point = qdrant_client.retrieve(
            collection_name=COLLECTION_NAME,
            ids=[doc_id]
        )
        
        if not point:
            return jsonify({'error': 'Document not found'}), 404
        
        return jsonify({
            'id': point[0].id,
            'text': point[0].payload.get('text'),
            'metadata': point[0].payload.get('metadata'),
            'created_at': point[0].payload.get('created_at')
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

