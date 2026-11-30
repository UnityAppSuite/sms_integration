# Copyright (c) 2025, Hybrowlabs Technology and contributors
# For license information, please see license.txt

import unittest
from unittest.mock import Mock, patch

import requests

import sms_integration.utils.sms as sms


def _provider():
	doc = Mock()
	doc.sms_provider = "Business Lead"
	doc.sender_id = "TESTHD"
	doc.platform_entity_id = "1101000000000"
	doc.channel = "2"
	doc.dcs = 0
	doc.flash_sms = 0
	doc.route = 1
	doc.get_password.return_value = "secret-key"
	return doc


class TestBusinessLeadSMS(unittest.TestCase):
	"""Business Lead sending without a live account or a real SMS."""

	def _send(self, get):
		log = Mock()
		with patch.object(sms.requests, "get", side_effect=get) as got, patch.object(sms.frappe, "logger", return_value=log):
			result = sms.business_lead_send_sms(_provider(), "919876500001", "123456 is your OTP", "1107000000000")
		return result, got

	def test_the_request_has_a_timeout_so_a_hung_provider_cannot_hold_a_worker(self):
		response = Mock()
		response.json.return_value = {"status": "success"}
		result, got = self._send(lambda *a, **k: response)
		self.assertTrue(result)
		self.assertEqual(got.call_args.kwargs.get("timeout"), 15)

	def test_a_timeout_is_a_failed_send_not_an_exception(self):
		result, _got = self._send(requests.Timeout("slow"))
		self.assertFalse(result)
