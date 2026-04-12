import unittest

from app import app


class ApiContractTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_health_envelope(self):
        response = self.client.get('/api/v1/health')
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertTrue(payload['success'])
        self.assertIn('data', payload)
        self.assertIn('message', payload)

    def test_openapi_endpoint(self):
        response = self.client.get('/api/v1/openapi.json')
        self.assertEqual(response.status_code, 200)
        payload = response.get_json()
        self.assertEqual(payload['openapi'], '3.0.3')
        self.assertIn('components', payload)
        self.assertIn('schemas', payload['components'])
        self.assertIn('ChatRequest', payload['components']['schemas'])
        self.assertIn('TripRequest', payload['components']['schemas'])
        self.assertIn('PlaceLookupRequest', payload['components']['schemas'])
        self.assertIn('budget', payload['components']['schemas']['PlaceLookupRequest']['properties'])
        self.assertIn('style', payload['components']['schemas']['PlaceLookupRequest']['properties'])
        self.assertIn('budget', payload['components']['schemas']['ItineraryRequest']['properties'])
        self.assertIn('style', payload['components']['schemas']['ItineraryRequest']['properties'])
        self.assertIn('/chat', payload['paths'])
        self.assertIn('/hotels', payload['paths'])
        self.assertIn('/hotel', payload['paths'])
        self.assertIn('/food', payload['paths'])
        self.assertIn('/foods', payload['paths'])
        self.assertIn('/itinerary', payload['paths'])
        self.assertIn('/itineraries', payload['paths'])
        self.assertIn('post', payload['paths']['/hotels'])
        self.assertIn('post', payload['paths']['/food'])
        self.assertIn('post', payload['paths']['/itinerary'])

    def test_signup_login_token_chat_and_trips(self):
        signup = self.client.post('/api/v1/auth/signup', json={
            'username': 'contract_user',
            'password': 'secret123',
        })
        self.assertIn(signup.status_code, [201, 409])

        login = self.client.post('/api/v1/auth/login', json={
            'username': 'contract_user',
            'password': 'secret123',
        })
        self.assertEqual(login.status_code, 200)

        token_resp = self.client.post('/api/v1/auth/token', json={
            'username': 'contract_user',
            'password': 'secret123',
        })
        self.assertEqual(token_resp.status_code, 200)
        token = token_resp.get_json()['data']['access_token']
        auth_header = {'Authorization': f'Bearer {token}'}

        me = self.client.get('/api/v1/auth/me', headers=auth_header)
        self.assertEqual(me.status_code, 200)

        chat = self.client.post('/api/v1/chat', json={
            'message': 'Give one budget travel tip for Goa',
            'history': [
                {'role': 'user', 'content': 'I have 3 days'},
                {'role': 'assistant', 'content': 'Great!'}
            ]
        })
        self.assertEqual(chat.status_code, 200)
        self.assertTrue(chat.get_json()['success'])

        trip = self.client.post('/api/v1/trip', json={
            'query': 'Plan a 2 day Goa trip',
            'save': True,
        }, headers=auth_header)
        self.assertEqual(trip.status_code, 200)

        trips = self.client.get('/api/v1/trips', headers=auth_header)
        self.assertEqual(trips.status_code, 200)
        self.assertIn('count', trips.get_json()['data'])

    def test_invalid_json_contract(self):
        response = self.client.post(
            '/api/v1/chat',
            data='not-json',
            headers={'Content-Type': 'application/json'},
        )
        self.assertEqual(response.status_code, 400)
        payload = response.get_json()
        self.assertFalse(payload['success'])
        self.assertIn('error', payload)

    def test_food_hotels_itinerary_support_get_post_and_aliases(self):
        hotels_get = self.client.get('/api/v1/hotels?city=Tokyo')
        self.assertEqual(hotels_get.status_code, 200)
        self.assertTrue(hotels_get.get_json()['success'])

        hotels_post = self.client.post('/api/v1/hotel', json={'city': 'Tokyo'})
        self.assertEqual(hotels_post.status_code, 200)
        self.assertTrue(hotels_post.get_json()['success'])

        food_get = self.client.get('/api/v1/food?city=Delhi')
        self.assertEqual(food_get.status_code, 200)
        self.assertTrue(food_get.get_json()['success'])

        food_post = self.client.post('/api/v1/foods', json={'city': 'Delhi'})
        self.assertEqual(food_post.status_code, 200)
        self.assertTrue(food_post.get_json()['success'])

        itinerary_get = self.client.get('/api/v1/itinerary?destination=Paris')
        self.assertEqual(itinerary_get.status_code, 200)
        self.assertTrue(itinerary_get.get_json()['success'])

        itinerary_post = self.client.post('/api/v1/itineraries', json={'destination': 'Paris'})
        self.assertEqual(itinerary_post.status_code, 200)
        self.assertTrue(itinerary_post.get_json()['success'])


if __name__ == '__main__':
    unittest.main()
