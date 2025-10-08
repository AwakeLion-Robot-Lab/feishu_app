import os
import json
import concurrent.futures
import lark_oapi as lark
from dotenv import load_dotenv, find_dotenv
from lark_oapi.api.im.v1 import *
from lark_oapi.event.callback.model.p2_card_action_trigger import (
    P2CardActionTrigger,
    P2CardActionTriggerResponse,
)

# load configuration from .env
load_dotenv(find_dotenv())
app_id: str = os.getenv("APP_ID")
app_secret: str = os.getenv("APP_SECRET")
encrypt_key: str = os.getenv("ENCRYPT_KEY")
verification_token: str = os.getenv("VERIFICATION_TOKEN")
admin_group_id: str = os.getenv("ADMIN_GROUP_ID")
setting_card_id: str = os.getenv("PUBLICITY_SETTING_CARD_ID")
setting_finish_card_id: str = os.getenv("PUBLICITY_SETTING_FINISH_CARD_ID")
setting_cancel_card_id: str = os.getenv("PUBLICITY_SETTING_CANCEL_CARD_ID")
sending_card_id: str = os.getenv("PUBLICITY_SENDING_CARD_ID")

executor = concurrent.futures.ThreadPoolExecutor(max_workers=3)
receive_event_ids = set()
card_trigger_event_ids = set()

def create_client(app_id: str, app_secret: str) -> lark.Client:
    """
        create client for self-built feishu app, to get tenant access token
        Args:
            app_id(string): app id
            app_secret(string): app secret
        Return:
            lark client
    """
    return lark.Client.builder() \
        .app_id(app_id) \
        .app_secret(app_secret) \
        .log_level(lark.LogLevel.DEBUG) \
        .build()


def create_ws_client(app_id: str, app_secret: str, event_handler: lark.EventDispatcherHandler) -> lark.ws.Client:
    """
        create ws client for receiving events using long connection, to receive events like card
        Args:
            app_id(string): app id
            app_secret(string): app secret
            event_handler(lark.EventDispatcherHandler): event dispatcher handler
        Return:
            lark ws client
    """
    return lark.ws.Client(
        app_id=app_id,
        app_secret=app_secret,
        event_handler=event_handler,
        log_level=lark.LogLevel.DEBUG,
    )

client = create_client(app_id, app_secret)

def send_message(receive_id_type: str, receive_id: str, msg_type: str, content: str) -> CreateMessageResponse:
    """
        send message
        Args:
            receive_id_type(string): receive id type
            receive_id(string): receive id
            msg_type(string): message type
            content(string): message content
        Return:
            create message response
    """
    req: CreateMessageRequest =  CreateMessageRequest.builder() \
        .receive_id_type(receive_id_type) \
        .request_body(
            CreateMessageRequestBody.builder()
            .receive_id(receive_id)
            .msg_type(msg_type)
            .content(content)
            .build()
        ) \
        .build()

    res = client.im.v1.message.create(req)
    if not res.success():
        lark.logger.error(
            f"client.im.v1.message.create failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")

    return res

def upload_photo(client: lark.Client):
    """
    upload photo
    Args:
        client(lark.Client): client
    """
    

def get_user_chats(client: lark.Client) -> list[dict]:
    """
    get user chats data
    Args:
        client(lark.Client): client
    Return:
        list[dict]: list of [chat_name, chat_id, avatar_url]
    Note:
        this function use tenant_access_token to get participated chats of tenant——also this publicity bot, instead of user_access_token
    """

    chats_list_dict: list[dict] = []
    page_token: str = ""
    has_more: bool = True

    while has_more:
        req: ListChatRequest = ListChatRequest.builder() \
            .user_id_type("open_id") \
            .sort_type("ByCreateTimeAsc") \
            .page_token(page_token) \
            .page_size(30) \
            .build()

        res: ListChatResponse = client.im.v1.chat.list(req)
        if not res.success():
            lark.logger.error(
                f"client.im.v1.chat.list failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
            break

        for chat_data in res.data.items:
            chats_list_dict.append({
                "chat_name": chat_data.name,
                "chat_id": chat_data.chat_id,
            })
        has_more = res.data.has_more
        page_token = res.data.page_token if has_more else ""

    return chats_list_dict

def put_top_notice(chat_id: str, action_type: int, message_id: str|None) -> PutTopNoticeChatTopNoticeResponse:
    """
        put specific message top notice
        Args:
            chat_id(string): chat id
            action_type(int): action type, 1 is message type, 2 is group notice type
            message_id(string|None): message id
        Note:
            if action type == 1, message_id is essential, or not
        Return:
            put top notice response
    """
    req: PutTopNoticeChatTopNoticeRequest = PutTopNoticeChatTopNoticeRequest.builder() \
        .chat_id(chat_id) \
        .request_body(PutTopNoticeChatTopNoticeRequestBody.builder()
            .chat_top_notice([ChatTopNotice.builder()
                .action_type(str(action_type))
                .message_id(message_id)
                .build()
                ])
            .build()) \
        .build()

    res = client.im.v1.chat_top_notice.put_top_notice(req)
    if not res.success():
        lark.logger.error(
            f"client.im.v1.chat_top_notice.put_top_notice failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")

    return res

def send_publicity_setting_card(client: lark.Client, group_id: str) -> CreateMessageResponse:
    """
        send publicity settings card to group while receive @bot message
        Args:
            client(lark.Client): lark client
            group_id(string): group id
        Return:
            create message response
    """
    # get and set operator chats name and its id
    # you can get format of card variable from reference: https://open.feishu.cn/document/feishu-cards/feishu-card-cardkit/configure-card-variables#2fa38262
    option_list = []
    for chat_dict in get_user_chats(client):
        option = {
            "text": chat_dict["chat_name"],
            "value": chat_dict["chat_id"],
        }
        option_list.append(option)

    content = json.dumps(
        {
            "type": "template",
            "data": {
                "template_id": setting_card_id,
                "template_variable": {
                    "user_chats_name": option_list
                }
            },
        }
    )
    return send_message("chat_id", group_id, "interactive", content)

def group_chat_receive_callback(data: P2ImMessageReceiveV1) -> None:
    """
        group chat receive callback
        Args:
            data: group chat data
    """
    if data.header.event_id in receive_event_ids:
        return

    receive_event_ids.add(data.header.event_id)

    receive_group_id = data.event.message.chat_id
    if receive_group_id != admin_group_id:
        content = json.dumps(
            {
                "text": f"只有组长联席会才有权限发布公示哦~",
            }
        )
        send_message("chat_id", receive_group_id, "text", content)

    else:
        send_publicity_setting_card(client, admin_group_id)

def card_action_trigger_callback(data: P2CardActionTrigger) -> P2CardActionTriggerResponse|None:
    """
        card action trigger callback while publicity setting has submitted
        Args:
            data: card action trigger
        Return:
            card action trigger response or None
    """
    if data.header.event_id in card_trigger_event_ids:
        return None

    card_trigger_event_ids.add(data.header.event_id)

    action = data.event.action
    publicity_title: str = ""
    publicity_content: str = ""
    publicity_start_date: str = ""
    publicity_end_date: str = ""
    # NOTE(siyiya): dropdown options return value type is list[str], while the selection is sing selection, so just use with `for` iteration
    publicity_chat_id: list[str] = []

    # get specific value from form value dict
    # reference: https://open.feishu.cn/document/feishu-cards/card-callback-communication#4bcfdf47
    if action.form_value:
        input_values = action.form_value
        if "Input_by9wxa4zqi6" in input_values:
            publicity_title = input_values["Input_by9wxa4zqi6"]

        if "Input_u6gq9i4bp3f" in input_values:
            publicity_content = input_values["Input_u6gq9i4bp3f"]

        if "DateTimePicker_sczj2qdmdi" in input_values:
            publicity_start_date = input_values["DateTimePicker_sczj2qdmdi"]

        if "DateTimePicker_3ojxgbtwkkm" in input_values:
            publicity_end_date = input_values["DateTimePicker_3ojxgbtwkkm"]

        if "MultiSelect_xuuq9f2ass" in input_values:
            publicity_chat_id = input_values["MultiSelect_xuuq9f2ass"]

    if not action.value:
        lark.logger.error("action.value is None")
        return None

    if action.value["action"] == "publicity_submit":
        # send publicity to specific group
        specific_group_content = json.dumps(
            {
                "type": "template",
                "data": {
                    "template_id": sending_card_id,
                    "template_variable": {
                        "publicity_title": publicity_title,
                        "publicity_content": publicity_content,
                        "publicity_start_date": publicity_start_date.split(' ')[0],  # delete timezone part
                        "publicity_end_date": publicity_end_date.split(' ')[0],      # delete timezone part
                        "publicity_operator_id": {"id": data.event.operator.open_id},
                    },
                },
            }
        )

        def send_publicity_message():
            """
                send publicity message
            """
            for selected_chat_id in publicity_chat_id:
                send_message_res = send_message("chat_id", selected_chat_id, "interactive", specific_group_content)
                if not send_message_res.success():
                    lark.logger.error(f"fail to send publicity message to {selected_chat_id}, code: {send_message_res.code}, msg: {send_message_res.msg}, log_id: {send_message_res.get_log_id()}, resp: \n{json.dumps(json.loads(send_message_res.raw.content), indent=4, ensure_ascii=False)}")
                put_top_notice(selected_chat_id, 1, send_message_res.data.message_id)

        # send publicity message to selected chats asynchronously
        executor.submit(send_publicity_message)

        # update card to admin group
        admin_group_content = {
            "toast": {
                "type": "info",
                "content": "已发送公示到工作群~",
                "i18n": {"zh_cn": "已发送公示到工作群~", "en_us": "send to work group successfully~"},
            },
            "card":{
                "type": "template",
                "data": {
                    "template_id": setting_finish_card_id,
                }
            }
        }
        return P2CardActionTriggerResponse(admin_group_content)

    elif action.value["action"] == "publicity_cancel":
        admin_group_content = {
            "toast": {
                "type": "info",
                "content": "已取消本次的公示设置~",
                "i18n": {"zh_cn": "已取消本次的公示设置~", "en_us": "this publicity setting has been cancelled~"},
            },
            "card": {
                "type": "template",
                "data": {
                    "template_id": setting_cancel_card_id,
                }
            }
        }
        return P2CardActionTriggerResponse(admin_group_content)

    else:
        return P2CardActionTriggerResponse({})

event_handler = (
    lark.EventDispatcherHandler.builder(encrypt_key, verification_token)
    .register_p2_im_message_receive_v1(group_chat_receive_callback)
    .register_p2_card_action_trigger(card_action_trigger_callback)
    .build()
)
ws_client = create_ws_client(app_id, app_secret, event_handler)

def main():
    try:
        lark.logger.info("starting feishu websocket client...")
        ws_client.start()
    except KeyboardInterrupt:
        lark.logger.info("keyboard interrupt, exiting...")
    except Exception as ex:
        lark.logger.error(f"runtime error: {str(ex)}")
    finally:
        lark.logger.info("publicity robot has been shut down")

if __name__ == "__main__":
    main()