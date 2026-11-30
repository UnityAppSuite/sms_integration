import frappe
import requests
from frappe.utils import cint

@frappe.whitelist()
def send_sms(phone_number, sms_template, context={}, sender_id=None, doc=None):
    """
    Send SMS using the selected provider

    Args:
        phone_number (str): Phone number to send SMS
        sms_template (str): SMS Template ID to use (DocType: SMS Template)
        sender_id (str, optional): Sender ID. Defaults to None.
        context (dict, optional): Context to render the SMS Template. Defaults to {}.
    """
    try:
        if not doc:
            doc = frappe.get_doc("SMS Provider", {"default_sending": 1})
        sms_template_doc = frappe.get_doc("SMS Template", sms_template)
        message = frappe.render_template(sms_template_doc.message, context)
        if doc.sms_provider == "Business Lead":
            return business_lead_send_sms(
                doc,
                phone_number,
                message,
                sms_template_doc.template_id,
                sender_id,
            )
        elif doc.sms_provider == "2Factor":
            return two_factor_send_sms(
                doc,
                phone_number,
                message,
                sms_template_doc.template_id,
                sender_id,
            )
        elif doc.sms_provider == "SMS Solutions":
            return sms_solutions_send_sms(
                doc,
                phone_number,
                message,
                sms_template_doc.template_id,
                sender_id,
                context
            )
        else:
            frappe.log_error(title="SMS provider not found", message=f"No handler for provider {doc.sms_provider!r}; SMS to {phone_number} not sent")
    except frappe.ValidationError:
        raise
    except Exception:
        frappe.log_error(title="Failed to send SMS", message=f"To {phone_number}\n{frappe.get_traceback()}")
        return False


def business_lead_send_sms(doc, phone_number, message, template_id, sender_id=None):
    """
    Send SMS using Business Lead

    Args:
        doc (Document): SMS Provider Settings Document
        phone_number (str): Phone number to send SMS
        message (str): Message to send
        template_id (str): Template ID to use
        sender_id (str, optional): Sender ID. Defaults to None.
    """
    if not phone_number:
        frappe.throw("Phone Number is required to send SMS.")
    if not message:
        frappe.throw("Message is required to send SMS.")

    url = "http://login.businesslead.co.in/api/mt/SendSMS"
    params = {
        "apikey": doc.get_password(fieldname="api_key", raise_exception=False),
        "senderid": sender_id or doc.sender_id,
        "channel": doc.channel,
        "dcs": cint(doc.dcs),
        "flashsms": cint(doc.flash_sms),
        "number": phone_number,
        "text": message,
        "route": cint(doc.route),
        "dlttemplateid": template_id,
        "peid": doc.platform_entity_id,
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        res = response.json()
        if res.get("status") == "success":
            return True
        else:
            frappe.logger("sms_integration").exception(
                f"Failed to send SMS: {phone_number} {response.status_code}, {response.text}"
            )
            return False
    except requests.RequestException as e:
        frappe.logger("sms_integration").exception(
            f"Failed to send SMS: {phone_number} {e}"
        )
        return False


def two_factor_send_sms(doc, phone_number, message, template_id, sender_id=None):
    """Send one transactional SMS through 2Factor without changing the caller contract."""
    if not phone_number:
        frappe.throw("Phone Number is required to send SMS.")
    if not message:
        frappe.throw("Message is required to send SMS.")

    if not doc.platform_entity_id:
        frappe.throw("Platform Entity Id (DLT PE ID) is required to send SMS via 2Factor.")
    if not template_id:
        frappe.throw("Template ID (DLT content template ID) is required to send SMS via 2Factor.")

    data = {
        "module": "TRANS_SMS",
        "apikey": doc.get_password(fieldname="api_key", raise_exception=False),
        "to": phone_number,
        "from": sender_id or doc.sender_id,
        "msg": message,
        "peid": doc.platform_entity_id,
        "ctid": template_id,
    }

    log = frappe.logger("sms_integration")
    try:
        response = requests.post("https://2factor.in/API/R1/", data=data, timeout=15)
    except requests.RequestException as e:
        log.error(f"Failed to reach 2Factor: {e}")
        return False

    try:
        result = response.json()
    except ValueError:
        log.error(f"2Factor returned a non-JSON response: HTTP {response.status_code}")
        return False

    if response.ok and result.get("Status") == "Success":
        return True

    log.error(f"2Factor rejected SMS: HTTP {response.status_code}; details={result.get('Details')}")
    return False


def sms_solutions_send_sms(doc, phone_number, message, template_id, sender_id=None, context={}):
    """
    Send SMS using SMS Solutions

    Args:
        doc (Document): SMS Provider Settings Document
        phone_number (str): Phone number to send SMS
        message (str): Message to send
        template_id (str): Template ID to use
        sender_id (str, optional): Sender ID. Defaults to None.
        context (dict, optional): Context to render the SMS Template. Defaults to {}.
    """
    pass
