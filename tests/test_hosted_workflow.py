import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from workflow import booking
from workflow.safe_fetch import validate, UnsafeURL, read_page
from workflow.store import Store, StorageUnavailable

NOW=datetime(2026,1,1,tzinfo=timezone.utc)
class BookingTests(unittest.TestCase):
    def setUp(self): self.state={'appointments':[],'opt_outs':[]}
    def make(self,call='a', start='2026-01-03T12:00:00+00:00'):
        return booking.appointment('Demo Caller','555-0100',start,call,NOW)
    def test_idempotence_and_conflicts(self):
        one=booking.add(self.state,self.make())
        self.assertEqual(booking.add(self.state,self.make())['id'],one['id'])
        with self.assertRaises(booking.BookingError): booking.add(self.state,self.make('b','2026-01-03T12:15:00+00:00'))
        with self.assertRaises(booking.BookingError): booking.add(self.state,self.make('a','2026-01-04T12:00:00+00:00'))
        booking.reply(self.state,one['id'],'X')
        self.assertEqual(booking.add(self.state,self.make('b'))['status'],'booked')
    def test_reminders_stop_and_revenue(self):
        first=booking.add(self.state,self.make())
        self.assertEqual(len(first['reminders']),3)
        self.assertEqual(booking.reply(self.state,first['id'],'STOP'),'opted out')
        self.assertEqual(first['reminders'],[])
        second=booking.add(self.state,self.make('b','2026-01-04T12:00:00+00:00'))
        self.assertEqual(second['reminders'],[])
        self.assertEqual(booking.revenue(self.state,150)['simulated_active_value'],300)
        with self.assertRaises(ValueError): booking.revenue(self.state,float('nan'))
    def test_requires_future_and_timezone(self):
        for date in ('2026-01-03T12:00:00','2025-01-01T12:00:00Z','invalid'):
            with self.assertRaises(booking.BookingError): self.make(start=date)
    def test_portfolio_requests_are_not_bookings_until_manually_confirmed(self):
        start=(datetime.now(timezone.utc)+timedelta(days=3)).isoformat()
        first=self.make('portfolio-1',start); first.update(status='pending_confirmation',reminders=[])
        second=self.make('portfolio-2',start); second.update(status='pending_confirmation',reminders=[])
        booking.add(self.state,first); booking.add(self.state,second)
        estimate=booking.revenue(self.state,150)
        self.assertEqual(estimate['counts']['pending_confirmation'],2)
        self.assertEqual(estimate['simulated_active_value'],0)
        self.assertEqual(estimate['estimated_request_value'],300)
        self.assertEqual(booking.reply(self.state,first['id'],'C'),'confirmed')
        self.assertEqual(len(first['reminders']),3)
        self.assertEqual(booking.revenue(self.state,150)['simulated_active_value'],150)

class FetchTests(unittest.TestCase):
    @patch('workflow.safe_fetch.socket.getaddrinfo')
    def test_private_mixed_and_multicast_blocked(self, dns):
        for ips in (['127.0.0.1'],['8.8.8.8','10.0.0.1'],['224.0.0.1'],['169.254.169.254']):
            dns.return_value=[(2,1,6,'',(ip,443)) for ip in ips]
            with self.assertRaises(UnsafeURL): validate('https://example.com/')
    @patch('workflow.safe_fetch.socket.getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))])
    def test_blocks_custom_ports_and_credentials(self, dns):
        for url in ('https://user:pass@example.com/','https://example.com:8443/','file:///etc/passwd'):
            with self.assertRaises(UnsafeURL): validate(url)
    @patch('workflow.safe_fetch.fetch')
    @patch('workflow.safe_fetch.validate',return_value=(__import__('urllib.parse',fromlist=['urlsplit']).urlsplit('https://example.com/'), 'example.com',['8.8.8.8']))
    def test_robots_disallowed_stops_page(self, validate_mock, fetch):
        fetch.return_value=('https://example.com/robots.txt','text/plain','User-agent: *\nDisallow: /')
        with self.assertRaises(UnsafeURL): read_page('https://example.com/')
        self.assertEqual(fetch.call_count,1)

class StoreTests(unittest.TestCase):
    def test_missing_configuration_fails_closed(self):
        with patch.dict('os.environ',{},clear=True):
            with self.assertRaises(StorageUnavailable): Store()
    def test_session_tokens_hashed_and_validated(self):
        token='a'*43
        self.assertNotIn(token,Store.key(token))
        self.assertEqual(len(Store.key(token)),64)
        with self.assertRaises(ValueError): Store.key('short')

if __name__=='__main__': unittest.main()

class SupabaseStoreTests(unittest.TestCase):
    @patch('workflow.store.requests.request')
    def test_secret_header_and_conflict_fail_closed(self, request):
        from types import SimpleNamespace
        def response(data):
            return SimpleNamespace(content=b'1',raise_for_status=lambda:None,json=lambda:data)
        request.side_effect=[response([{'state':{'appointments':[]},'revision':1}]),response([])]
        store=Store('https://project.supabase.co','sb_secret_test')
        with self.assertRaisesRegex(ValueError,'changed or expired'):
            with store.locked_session('a'*43) as state: state['appointments'].append({'id':'one'})
        self.assertEqual(request.call_args.kwargs['headers']['apikey'],'sb_secret_test')
        self.assertNotIn('Authorization',request.call_args.kwargs['headers'])
    @patch('workflow.store.requests.request')
    def test_storage_errors_do_not_expose_secrets(self, request):
        import requests
        request.side_effect=requests.ConnectionError('private credential')
        store=Store('https://project.supabase.co','sb_secret_test')
        with self.assertRaises(StorageUnavailable) as error: store.load('a'*43)
        self.assertNotIn('private credential',str(error.exception))
