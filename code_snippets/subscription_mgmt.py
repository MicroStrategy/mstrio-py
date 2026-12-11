"""This is the demo script to show how administrator can manage subscriptions.

This script will not work without replacing parameters with real values.
Its basic goal is to present what can be done with this module and to
ease its usage.
"""

from mstrio.distribution_services import (
    CacheType,
    CacheUpdateSubscription,
    Content,
    EmailSubscription,
    FileSubscription,
    FTPSubscription,
    HistoryListSubscription,
    Image,
    ExcelTemplate,
    get_excel_template,
    get_image,
    list_excel_templates,
    list_images,
    list_personal_addresses,
    list_subscriptions,
    list_subscriptions_cross_projects,
    Subscription,
    SubscriptionManager
)
from mstrio.modeling import Prompt
from mstrio.project_objects import Report
from mstrio.users_and_groups.user import User
from mstrio.connection import get_connection

# Define a variable which can be later used in a script
PROJECT_NAME = $project_name  # Project to connect to
PROJECT_ID = $project_id

# Create connection based on connection data
CONN = get_connection(connectionData, project_name=PROJECT_NAME)

# Define variables which can be later used in a script
EMAIL_SUBSCRIPTION_NAME = $email_subscription_name
# see distribution_services/subscription/content.py for available options
FORMAT_TYPE = $format_type
EMAIL_SUBJECT = $email_subject
SCHEDULE_ID = $schedule_id
CONTENT_ID = $content_id
# see distribution_services/subscription/content.py for available options
CONTENT_TYPE = $content_type
RECIPIENT_ID = $recipient_id
RECIPIENT_ID_2 = $recipient_id_2
RECIPIENT_ID_3 = $recipient_id_3

# Create an email subscription
EMAIL_SUB = EmailSubscription.create(
    connection=CONN,
    name=EMAIL_SUBSCRIPTION_NAME,
    project_name=PROJECT_NAME,
    contents=Content(
        id=CONTENT_ID,
        type=CONTENT_TYPE,
        personalization=Content.Properties(format_type=FORMAT_TYPE)
    ),
    schedules=[SCHEDULE_ID],
    recipients=[RECIPIENT_ID],
    email_subject=EMAIL_SUBJECT
)

# Define variables which can be later used in a script
FILE_SUBSCRIPTION_NAME = $file_subscription_name
FILE_NAME = $file_name
ZIP_FILE_NAME = $zip_file_name
ZIP_PASSWORD = $zip_password

# Create a file subscription
FILE_SUB = FileSubscription.create(
    connection=CONN,
    name=FILE_SUBSCRIPTION_NAME,
    project_name=PROJECT_NAME,
    contents=Content(
        id=CONTENT_ID,
        type=CONTENT_TYPE,
        personalization=Content.Properties(format_type=FORMAT_TYPE)
    ),
    schedules=[SCHEDULE_ID],
    recipients=[RECIPIENT_ID_3],
    filename=FILE_NAME,
    zip_password_protect=True,
    zip_filename=ZIP_FILE_NAME,
    zip_password=ZIP_PASSWORD
)

# Create and execute a file subscription for a prompted report.
PROMPTED_REPORT_ID = $prompted_report_id
PROMPT_KEY = $prompt_key
PROMPT_ANSWERS = "<PLACEHOLDER_FOR_PROMPT_ANSWERS>"

PROMPTED_REPORT = Report(connection=CONN, id=PROMPTED_REPORT_ID)
PROMPT_ANSWER = Prompt(key=PROMPT_KEY, answers=PROMPT_ANSWERS)
PROMPTED_REPORT.answer_prompts([PROMPT_ANSWER], force=True)

PROMPTED_FILE_SUB = FileSubscription.create(
    connection=CONN,
    name=FILE_SUBSCRIPTION_NAME,
    filename=FILE_NAME,
    project_name=PROJECT_NAME,
    contents=Content(
        id=PROMPTED_REPORT.id,
        type=Content.Type.REPORT,
        personalization=Content.Properties(
            format_type=FORMAT_TYPE,
            prompt=Content.Properties.Prompt(
                enabled=True,
                instance_id=PROMPTED_REPORT.instance_id,
            ),
        ),
    ),
    schedules=[SCHEDULE_ID],
    recipients=[RECIPIENT_ID_3],
)

# Prompt answers can also be updated before an on-demand execution.
PROMPTED_FILE_SUB.answer_prompts([PROMPT_ANSWER], force=True)
PROMPTED_FILE_SUB.execute()

# Define variables which can be later used in a script
FTP_SUBSCRIPTION_NAME = $ftp_subscription_name
FTP_ADDRESS_NAME = $ftp_address_name
PHYSICAL_ADDRESS = $physical_address
DEVICE_ID = $ftp_device_id
# FTP sub needs a user with FTP Device address
# Create FTP address for user
USER = User(connection=CONN, id=RECIPIENT_ID_3)
USER.add_address(
    name=FTP_ADDRESS_NAME,
    address=PHYSICAL_ADDRESS,
    delivery_type='FTP',
    device_id=DEVICE_ID,
)
# Create an ftp subscription
FTP_SUB = FTPSubscription.create(
    connection=CONN,
    name=FTP_SUBSCRIPTION_NAME,
    project_name=PROJECT_NAME,
    contents=Content(
        id=CONTENT_ID,
        type=CONTENT_TYPE,
        personalization=Content.Properties(format_type=FORMAT_TYPE)
    ),
    schedules=[SCHEDULE_ID],
    recipients=[RECIPIENT_ID_3],
    filename=FILE_NAME,
    zip_password_protect=True,
    zip_filename=ZIP_FILE_NAME,
    zip_password=ZIP_PASSWORD
)

# Define variables which can be later used in a script
HISTORY_LIST_SUBSCRIPTION_NAME = $history_list_subscription_name
DELIVERY_EXPIRATION_DATE = $delivery_expiration_date

# Create a history list subscription
HL_SUB = HistoryListSubscription.create(
    connection=CONN,
    name=HISTORY_LIST_SUBSCRIPTION_NAME,
    project_name=PROJECT_NAME,
    contents=Content(
        id=CONTENT_ID,
        type=CONTENT_TYPE,
        personalization=Content.Properties(format_type=FORMAT_TYPE)
    ),
    schedules=[SCHEDULE_ID],
    recipients=[RECIPIENT_ID_3],
    do_not_create_update_caches=True,
    overwrite_older_version=True,
    re_run_hl=True
)

# Define variables which can be later used in a script
CACHE_SUBSCRIPTION_NAME = $cache_subscription_name
DELIVERY_EXPIRATION_TIME_ZONE = $delivery_expiration_time_zone

# Create a cache update subscription
CACHE_UPDATE_SUB = CacheUpdateSubscription.create(
    connection=CONN,
    project_name=PROJECT_NAME,
    name=CACHE_SUBSCRIPTION_NAME,
    contents=Content(
        id=CONTENT_ID,
        type=CONTENT_TYPE,
        personalization=Content.Properties(format_type=Content.Properties.FormatType.PDF),
    ),
    schedules=[SCHEDULE_ID],
    delivery_expiration_date=DELIVERY_EXPIRATION_DATE,
    delivery_expiration_timezone=DELIVERY_EXPIRATION_TIME_ZONE,
    send_now=True,
    recipients=[RECIPIENT_ID_3],
    cache_cache_type=CacheType.RESERVED
)  # see distribution_services/subscription/delivery.py for available options

# Define variables which can be later used in a script
CACHE_SUBSCRIPTION_NEW_NAME = $cache_subscription_new_name
OWNER_ID = $owner_id

# Change name and owner of a subscription
CACHE_UPDATE_SUB.alter(name=CACHE_SUBSCRIPTION_NEW_NAME, owner_id=OWNER_ID)

# Define variables which can be later used in a script
CUBE_CACHE_SUBSCRIPTION_NAME = $cube_cache_subscription_name
OLAP_CUBE_ID = $olap_cube_id

# Create a cache update subscription for an in-memory OLAP (Intelligent) cube
# (I-Server 11.6.0900 or newer); personalization defaults to HTML format
CUBE_CACHE_UPDATE_SUB = CacheUpdateSubscription.create(
    connection=CONN,
    project_name=PROJECT_NAME,
    name=CUBE_CACHE_SUBSCRIPTION_NAME,
    contents=Content(id=OLAP_CUBE_ID, type=Content.Type.CUBE),
    schedules=[SCHEDULE_ID],
    recipients=[RECIPIENT_ID_3],
)

# List a particular subscription type, for example Cache Update
CACHE_UPDATE_SUBS = [
    sub for sub in list_subscriptions(CONN, project_name=PROJECT_NAME)
    if isinstance(sub, CacheUpdateSubscription)
]

# Initialize manager for subscriptions on a chosen project
sub_mngr = SubscriptionManager(connection=CONN, project_name=PROJECT_NAME)
# Get all subscriptions from the given project (it is possible in two ways)
all_subs = list_subscriptions(connection=CONN, project_name=PROJECT_NAME)
all_subs = sub_mngr.list_subscriptions()

# Execute/delete subscriptions by passing theirs ids or Subscription objects
sub_mngr.execute([EMAIL_SUB.id])
sub_mngr.delete(
    [EMAIL_SUB, FTP_SUB, FILE_SUB, CACHE_UPDATE_SUB, CUBE_CACHE_UPDATE_SUB], force=True
)

# List available recipients of the subscription for the given content (default
# delivery type is an email)
sub_mngr.available_recipients(content_id=CONTENT_ID, content_type=CONTENT_TYPE)

# Define variables for listing related subscriptions for a report
REPORT_ID = $report_id

# List all subscriptions related to a specific object, for example a report
# This shows all subscriptions that use the report as content
report = Report(connection=CONN, id=REPORT_ID)
related_subs = report.list_related_subscriptions()

# You can also get the results as dictionaries instead of objects
related_subs_dict = report.list_related_subscriptions(to_dictionary=True)

# Get a single subscription
sub = Subscription(connection=CONN, subscription_id=HL_SUB.id)
# List all recipients of the given subscription and all available for this
# subscription
sub.recipients
sub.available_recipients()
# List all properties of the subscription as a dictionary
sub_properties = sub.list_properties()

# Define variables which can be later used in a script
USER_GROUP_ID = $user_group_id
CONTACT_ID = $contact_id
CONTACT_GROUP_ID = $contact_group_id
PERSONAL_ADDRESS_ID = $personal_address_id
RECIPIENT_ID_4 = $recipient_id_4

# Add/remove recipient(s) with given id(s)
sub.add_recipient(recipients=[RECIPIENT_ID_4])
sub.remove_recipient(recipients=[RECIPIENT_ID_4])

# Add recipients with specific recipient types and include types
# Add a single user as main recipient (TO)
sub.add_recipient(
    recipient_id=RECIPIENT_ID_4,
    recipient_type="USER",
    recipient_include_type="TO"
)

# Add a user group as CC recipient
sub.add_recipient(
    recipient_id=USER_GROUP_ID,
    recipient_type="USER_GROUP",
    recipient_include_type="CC"
)

# Add a contact as BCC recipient
sub.add_recipient(
    recipient_id=CONTACT_ID,
    recipient_type="CONTACT",
    recipient_include_type="BCC"
)

# Add multiple recipients with different types using dictionary format
sub.add_recipient(recipients=[
    {
        "id": CONTACT_GROUP_ID,
        "type": "CONTACT_GROUP",
        "includeType": "TO"
    },
    {
        "id": PERSONAL_ADDRESS_ID,
        "type": "PERSONAL_ADDRESS",
        "includeType": "CC"
    }
])

# As an alternate to subscription manager you can execute or delete a subscription
# directly from the subscription itself
sub.execute()
sub.delete(force=True)

# Define variables which can be later used in a script
USER_TO_REMOVE_ID = $user_to_remove_id
ADMIN_USER_ID = $admin_user_id

# Replace a user with an admin in all of its subscriptions (e.g. when user exits
# company)
for s in sub_mngr.list_subscriptions(to_dictionary=False):
    if USER_TO_REMOVE_ID in [r['id'] for r in s.recipients]:
        s.add_recipient(recipients=ADMIN_USER_ID)
        s.remove_recipient(recipients=USER_TO_REMOVE_ID)

PROMPTED_SUBSCRIPTION_ID = $prompted_subscription_id

prompted_sub = Subscription(connection=CONN, subscription_id=PROMPTED_SUBSCRIPTION_ID)

# Get prompt objects with their saved answers
PROMPTS = prompted_sub.list_prompts()
print(PROMPTS)

# Get the complete prompt definitions and saved answers as dictionaries for
# backup or audit purposes. Use refresh=True to retrieve the latest values.
PROMPT_DEFINITIONS = prompted_sub.list_prompts(
    to_dictionary=True,
    refresh=True,
)
print(PROMPT_DEFINITIONS)

PROMPT_KEY_1 = $prompt_key_1
PROMPT_KEY_2 = $prompt_key_2
PROMPT_1_ANSWERS = "<PLACEHOLDER_FOR_PROMPT_1_ANSWERS>"

# Prepare prompt answers
PROMPT_1 = Prompt(key=PROMPT_KEY_1, answers=PROMPT_1_ANSWERS)
PROMPT_2 = Prompt(key=PROMPT_KEY_2, use_default=True)

# Change prompted subscription answers
prompted_sub.answer_prompts(prompt_answers=[PROMPT_1, PROMPT_2], force=True)

# Execute prompted subscription with new answers
prompted_sub.execute()

# Partially update a subscription, change its owner, and execute it with
# prompt answers from a newly created content instance.
prompted_sub.patch(name=CACHE_SUBSCRIPTION_NEW_NAME, soft_disabled=False)
prompted_sub.change_owner(owner_id=OWNER_ID)
INSTANCE = prompted_sub.create_instance(content_id=CONTENT_ID)
prompted_sub.execute(
    content_id=CONTENT_ID,
    instance_id=INSTANCE["instanceId"],
)

# List subscriptions across projects and personal addresses.
cross_project_subscriptions = list_subscriptions_cross_projects(
    connection=CONN,
    project_ids=[PROJECT_ID],
)
personal_addresses = list_personal_addresses(CONN, delivery_type="EMAIL")

# Create and manage subscription images and Excel templates.
IMAGE_FILE_PATH = $image_file_path
IMAGE_NAME = $image_name
IMAGE_DESCRIPTION = $image_description
IMAGE_PATCH_DESCRIPTION = $image_patch_description
IMAGE_UPDATE_NAME = $image_update_name
IMAGE_UPDATE_DESCRIPTION = $image_update_description

with open(IMAGE_FILE_PATH, "rb") as image_file:
    image = Image.create(
        connection=CONN,
        name=IMAGE_NAME,
        description=IMAGE_DESCRIPTION,
        file=image_file,
    )
image = get_image(connection=CONN, id=image.id)
image.patch(description=IMAGE_PATCH_DESCRIPTION)
with open(IMAGE_FILE_PATH, "rb") as image_file:
    image.update(
        name=IMAGE_UPDATE_NAME,
        description=IMAGE_UPDATE_DESCRIPTION,
        file=image_file,
    )
images = list_images(connection=CONN, include_hidden=True)

EXCEL_TEMPLATE_FILE_PATH = $excel_template_file_path
EXCEL_TEMPLATE_NAME = $excel_template_name
EXCEL_TEMPLATE_DESCRIPTION = $excel_template_description
EXCEL_TEMPLATE_PATCH_NAME = $excel_template_patch_name
EXCEL_TEMPLATE_UPDATE_NAME = $excel_template_update_name
EXCEL_TEMPLATE_UPDATE_DESCRIPTION = $excel_template_update_description

with open(EXCEL_TEMPLATE_FILE_PATH, "rb") as excel_template_file:
    excel_template = ExcelTemplate.create(
        connection=CONN,
        name=EXCEL_TEMPLATE_NAME,
        description=EXCEL_TEMPLATE_DESCRIPTION,
        file=excel_template_file,
    )
excel_template = get_excel_template(
    connection=CONN,
    id=excel_template.id,
    show_sheets=True,
)
excel_template.patch(name=EXCEL_TEMPLATE_PATCH_NAME)
with open(EXCEL_TEMPLATE_FILE_PATH, "rb") as excel_template_file:
    excel_template.update(
        name=EXCEL_TEMPLATE_UPDATE_NAME,
        description=EXCEL_TEMPLATE_UPDATE_DESCRIPTION,
        file=excel_template_file,
    )
excel_templates = list_excel_templates(
    connection=CONN,
    include_hidden=True,
)

image.delete(force=True)
excel_template.delete(force=True)
