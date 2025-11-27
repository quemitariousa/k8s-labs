import unittest
from unittest.mock import patch, MagicMock
import json
from app import app

class TestFlaskApp(unittest.TestCase):
    def setUp(self):
        """Настройка тестового клиента перед каждым тестом"""
        self.app = app
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()
    
    @patch('app.redis_client')
    def test_cache_set_and_get(self, mock_redis):
        """Тест кеширования: сохранение и получение данных из Redis"""
        # Настройка mock объекта Redis
        mock_redis.set.return_value = True
        mock_redis.get.return_value = json.dumps({'message': 'test value'})
        mock_redis.ttl.return_value = -1
        
        # Тест: сохранение данных в кеш
        response = self.client.post('/cache/set', 
                                   json={'key': 'test_key', 'value': {'message': 'test value'}})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['key'], 'test_key')
        
        # Проверка вызова метода Redis
        mock_redis.set.assert_called_once()
        
        # Тест: получение данных из кеша
        response = self.client.get('/cache/get/test_key')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data['status'], 'hit')
        self.assertEqual(data['key'], 'test_key')
        self.assertEqual(data['value']['message'], 'test value')
        
        # Проверка вызова метода Redis
        mock_redis.get.assert_called_with('test_key')
    
    @patch('app.qdrant_client')
    def test_vector_add_document(self, mock_qdrant):
        """Тест добавления документа в векторную БД"""
        # Настройка mock объекта Qdrant
        mock_qdrant.upsert.return_value = None
        
        # Тест: добавление документа
        test_doc = {
            'id': 1,
            'text': 'Test document for vector search',
            'metadata': {'category': 'test', 'author': 'unittest'}
        }
        
        response = self.client.post('/vector/add', json=test_doc)
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        
        # Проверка ответа
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['id'], 1)
        self.assertEqual(data['text'], 'Test document for vector search')
        self.assertEqual(data['vector_size'], 128)
        
        # Проверка вызова метода Qdrant
        mock_qdrant.upsert.assert_called_once()
        call_args = mock_qdrant.upsert.call_args
        self.assertEqual(call_args.kwargs['collection_name'], 'documents')
        self.assertEqual(len(call_args.kwargs['points']), 1)
        
    @patch('app.qdrant_client')
    def test_vector_search(self, mock_qdrant):
        """Тест поиска похожих документов в векторной БД"""
        # Создание mock объектов для результатов поиска
        mock_result_1 = MagicMock()
        mock_result_1.id = 1
        mock_result_1.score = 0.95
        mock_result_1.payload = {
            'text': 'First matching document',
            'metadata': {'category': 'tech'},
            'created_at': '2024-11-24T12:00:00'
        }
        
        mock_result_2 = MagicMock()
        mock_result_2.id = 2
        mock_result_2.score = 0.87
        mock_result_2.payload = {
            'text': 'Second matching document',
            'metadata': {'category': 'science'},
            'created_at': '2024-11-24T13:00:00'
        }
        
        # Настройка mock объекта Qdrant
        mock_qdrant.search.return_value = [mock_result_1, mock_result_2]
        
        # Тест: поиск документов
        search_query = {
            'query': 'test search query',
            'limit': 2
        }
        
        response = self.client.post('/vector/search', json=search_query)
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        
        # Проверка ответа
        self.assertEqual(data['query'], 'test search query')
        self.assertEqual(data['count'], 2)
        self.assertEqual(len(data['results']), 2)
        
        # Проверка первого результата
        self.assertEqual(data['results'][0]['id'], 1)
        self.assertEqual(data['results'][0]['score'], 0.95)
        self.assertEqual(data['results'][0]['text'], 'First matching document')
        
        # Проверка второго результата
        self.assertEqual(data['results'][1]['id'], 2)
        self.assertEqual(data['results'][1]['score'], 0.87)
        self.assertEqual(data['results'][1]['text'], 'Second matching document')
        
        # Проверка вызова метода Qdrant
        mock_qdrant.search.assert_called_once()
        call_args = mock_qdrant.search.call_args
        self.assertEqual(call_args.kwargs['collection_name'], 'documents')
        self.assertEqual(call_args.kwargs['limit'], 2)

if __name__ == '__main__':
    unittest.main()

