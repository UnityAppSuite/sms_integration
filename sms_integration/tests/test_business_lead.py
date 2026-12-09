# Copyright (c) 2026, Hybrowlabs Technology and contributors
# For license information, please see license.txt

import unittest
from unittest.mock import Mock, patch

import requests

import sms_integration.utils.sms as sms
from sms_integration.utils import send_sms


class TestBusinessLeadSMS(unittest.TestCase):
	"""Business Lead failures leave the caller free to use email fallback."""

	def _provider(self):
		provider = Mock()
		provider.sms_provider = "Business Lead"
		provider.sender_id = "TESTHD"
		provider.channel = "Trans"
		provider.dcs = 0
		provider.flash_sms = 0
		provider.route = 1
		provider.platform_entity_id = "1101000000000"
		provider.get_password.return_value = "secret-key"
		return provider

	def test_connection_and_read_timeout_return_false_through_send_sms(self):
		for timeout_type in (requests.ConnectTimeout, requests.ReadTimeout):
			with self.subTest(timeout=timeout_type.__name__):
				log = Mock()
				template = Mock(message="OTP {{ otp }}", template_id="1107000000000")
				failure = timeout_type(
					"http://login.businesslead.co.in/api/mt/SendSMS"
					"?apikey=secret-key&number=919999999999&text=OTP%20123456"
				)

				def timed_out(*args, **kwargs):
					self.assertEqual(kwargs.get("timeout"), (5, 10))
					raise failure

				with (
					patch.object(sms.requests, "get", side_effect=timed_out) as requested,
					patch.object(sms.frappe, "get_doc", return_value=template),
					patch.object(sms.frappe, "render_template", return_value="OTP 123456"),
					patch.object(sms.frappe, "logger", return_value=log),
				):
					result = send_sms("919999999999", "OTP", {"otp": "123456"}, doc=self._provider())

				self.assertIs(result, False)
				requested.assert_called_once()
				log.error.assert_called_once()
				self.assertNotIn("secret-key", str(log.mock_calls))
				self.assertNotIn("919999999999", str(log.mock_calls))
				self.assertNotIn("123456", str(log.mock_calls))
				self.assertNotIn("http://", str(log.mock_calls))
				log.exception.assert_not_called()
				self.assertFalse(log.error.call_args.kwargs.get("exc_info", False))

	def test_rejection_does_not_log_response_content(self):
		response = Mock(status_code=200, text="secret-key 919999999999 OTP 123456")
		response.json.return_value = {"status": "error"}
		log = Mock()
		with (
			patch.object(sms.requests, "get", return_value=response),
			patch.object(sms.frappe, "logger", return_value=log),
		):
			result = sms.business_lead_send_sms(self._provider(), "919999999999", "OTP 123456", "template")

		self.assertIs(result, False)
		log.error.assert_called_once()
		self.assertNotIn("secret-key", str(log.mock_calls))
		self.assertNotIn("919999999999", str(log.mock_calls))
		self.assertNotIn("123456", str(log.mock_calls))
		log.exception.assert_not_called()
