import os
import json
import datetime
import calendar
import concurrent.futures
import lark_oapi as lark
from dotenv import load_dotenv, find_dotenv
from lark_oapi.api.im.v1 import *
from lark_oapi.api.im.v2 import *
from lark_oapi.api.bitable.v1 import *
from lark_oapi.api.attendance.v1 import *
from lark_oapi.event.callback.model.p2_card_action_trigger import (
    P2CardActionTrigger,
    P2CardActionTriggerResponse,
)

# codes can get from api https://open.feishu.cn/document/server-docs/attendance-v1/user_stats_data/query-2
THEORETICAL_DURATION_CODE="52104" # deprecated
ACTUAL_DURATION_CODE="52105"

# load configuration from .env
load_dotenv(find_dotenv())
app_id: str = os.getenv("APP_ID")
app_secret: str = os.getenv("APP_SECRET")
encrypt_key: str = os.getenv("ENCRYPT_KEY")
verification_token: str = os.getenv("VERIFICATION_TOKEN")
attendance_group_name: str = os.getenv("ATTENDANCE_GROUP_NAME")
admin_user_id: str = os.getenv("ADMIN_USER_ID")
folder_token: str = os.getenv("FOLDER_TOKEN")
app_token: str = os.getenv("APP_TOKEN")
theoretical_hours_setting_table_id: str = os.getenv("THEORETICAL_HOURS_SETTING_TABLE_ID")
theoretical_hours_setting_view_id: str = os.getenv("THEORETICAL_HOURS_SETTING_VIEW_ID")
attendance_setting_card_id: str = os.getenv("ATTENDANCE_SETTING_CARD_ID")
attendance_setting_cancel_card_id: str = os.getenv("ATTENDANCE_SETTING_CANCEL_CARD_ID")
attendance_sending_card_id: str = os.getenv("ATTENDANCE_SENDING_CARD_ID")
attendance_processing_card_id: str = os.getenv("ATTENDANCE_PROCESSING_CARD_ID")

datasheet_fields=[
    AppTableCreateHeader.builder()
    .field_name("用户ID")
    .type(1)
    .property(AppTableFieldProperty.builder().build())
    .build(),
    AppTableCreateHeader.builder()
    .field_name("用户姓名")
    .type(1)
    .property(AppTableFieldProperty.builder().build())
    .build(),
    AppTableCreateHeader.builder()
    .field_name("实际出勤时长")
    .type(2)
    .property(AppTableFieldProperty.builder()
              .formatter("0.00")
              .build())
    .build(),
    AppTableCreateHeader.builder()
    .field_name("理论出勤时长")
    .type(2)
    .property(AppTableFieldProperty.builder()
              .formatter("0.00")
              .build())
    .build(),
    AppTableCreateHeader.builder()
    .field_name("时长差")
    .type(2)
    .property(AppTableFieldProperty.builder()
              .formatter("0.00")
              .build())
    .build()
]

thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=3)
enter_event_ids = set()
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

def create_bitable(client: lark.Client, folder_token: str) -> str | None:
    """
        create bitable and get its app token
        Args:
            client: lark client
            folder_token: folder token
        Return:
            app token
    """
    req: CreateAppRequest = CreateAppRequest.builder() \
        .request_body(ReqApp.builder()
                      .name("醒狮少勤数据")
                      .folder_token(folder_token)
                      .build()) \
        .build()

    res: CreateAppResponse = client.bitable.v1.app.create(request=req)

    if not res.success():
        lark.logger.error(
            f"client.bitable.v1.app.create failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
        return None

    lark.logger.debug(lark.JSON.marshal(res.data, indent=4))
    return res.data.app.app_token


def create_table(client: lark.Client, app_token: str, fields: list[AppTableCreateHeader], table_name: str) -> str | None:
    """
        create table in table and get its table id
        Args:
            client: lark client
            app_token: app token
            fields: list of app table fields
            table_name(string): table name
        Return:
            table id
    """
    req = CreateAppTableRequest.builder() \
        .app_token(app_token) \
        .request_body(CreateAppTableRequestBody.builder()
                      .table(ReqTable.builder()
                             .name(table_name)
                             .fields(fields)
                             .build())
                      .build()) \
        .build()

    res: CreateAppTableResponse = client.bitable.v1.app_table.create(req)

    if not res.success():
        lark.logger.error(
            f"client.bitable.v1.app_table.create failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
        return None

    lark.logger.debug(lark.JSON.marshal(res.data, indent=4))

    return res.data.table_id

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

def get_query_month(query_date: str) -> list[datetime.datetime]:
    """
        get first day and last day of specific query month via query date
        Args:
            query_date(string): query date
        Return:
            first day and last day of the specific query month as a list which like [first_day, last_day]
    """
    query_datetime = datetime.datetime.strptime(query_date.split(' ')[0], "%Y-%m-%d")  # delete timezone part

    year = query_datetime.year
    month = query_datetime.month

    start_date = datetime.datetime(year, month, 1)

    _, last_day = calendar.monthrange(year, month)
    end_date = datetime.datetime(year, month, last_day)

    return [start_date, end_date]

def get_attendance_group_id(client: lark.Client, attendance_group_name: str) -> list[str] | None:
    """"
        get id of attendance group
        Args:
            client(lark.Client): client
            attendance_group_name(string): attendance group name
        Return:
            attendance group id
    """
    req: SearchGroupRequest = SearchGroupRequest.builder() \
        .request_body(SearchGroupRequestBody.builder()
                      .group_name(attendance_group_name)
                      .build()) \
        .build()

    res: SearchGroupResponse = client.attendance.v1.group.search(request=req)
    if not res.success():
        lark.logger.error(
            f"client.attendance.v1.group.search failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
        return None

    lark.logger.debug(lark.JSON.marshal(res.data, indent=4))
    return [attendance_group.group_id for attendance_group in res.data.group_list]


def get_user_ids(client: lark.Client, attendance_group_id: str) -> list[str]:
    """
    get user ids of attendance-group who need attendance
    Args:
        client(lark.Client): client
        attendance_group_id(string): attendance group id
    Return:
        user ids
    """
    user_ids: list[str] = []
    page_token: str = ""
    has_more: bool = True

    while has_more:
        """
            NOTE[siyiya]: member_clock_type == 1 means users who need attendance
            reference API: https://open.feishu.cn/document/attendance-v1/group/list_user
        """
        req = ListUserGroupRequest.builder() \
            .group_id(attendance_group_id) \
            .employee_type("employee_id") \
            .dept_type("open_id") \
            .page_size(30) \
            .member_clock_type(1) \
            .page_token(page_token) \
            .build()

        res = client.attendance.v1.group.list_user(req)

        if not res.success():
            lark.logger.error(
                f"client.attendance.v1.group.list_user failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
            break

        user_ids.extend([user.user_id for user in res.data.users])
        has_more = res.data.has_more
        page_token = res.data.page_token if has_more else ""

    lark.logger.debug(lark.JSON.marshal(user_ids, indent=4))
    return user_ids

def get_monthly_user_datas(client: lark.Client, user_ids: list[str], admin_user_id: str, start_date: datetime.datetime, end_date: datetime.datetime) -> \
list[UserStatsData] | None:
    """
    get specific monthly user datas
    Args:
        client(lark.Client): client
        user_ids(list): user ids
        admin_user_id(string): MANAGER user id
        start_date(datetime.datetime): start date
        end_date(datetime.datetime): end date
    Return:
        monthly user datas
    """
    req: QueryUserStatsDataRequest = QueryUserStatsDataRequest.builder() \
        .employee_type("employee_id") \
        .request_body(QueryUserStatsDataRequestBody.builder()
                      .locale("zh")
                      .stats_type("month")
                      .start_date(int(start_date.strftime("%Y%m%d")))
                      .end_date(int(end_date.strftime("%Y%m%d")))
                      .user_ids(user_ids)
                      .need_history(False)
                      .current_group_only(True)
                      .user_id(admin_user_id)
                      .build()) \
        .build()

    res: QueryUserStatsDataResponse = client.attendance.v1.user_stats_data.query(request=req)
    if not res.success():
        lark.logger.error(
            f"client.attendance.v1.user_stats_data.query failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
        return None

    # log is too much... deprecated
    # lark.logger.debug(lark.JSON.marshal(res.data, indent=4))
    return res.data.user_datas

def get_theoretical_hours_dict(client: lark.Client, app_token: str, table_id: str, view_id: str) -> dict:
    """
    get theoretical hours dict like {name: theoretical hours}
    Args:
        client(lark.Client): client
        app_token(string): app token
        table_id(string): table id
        view_id(string): view id
    Return:
        theoretical hours for each user as a dictionary {name: theoretical hours}
    """
    theoretical_hours_map = {}
    page_token: str = ""
    has_more: bool = True

    # get all records from table
    while has_more:
        table_records_req: SearchAppTableRecordRequest = SearchAppTableRecordRequest.builder() \
            .app_token(app_token) \
            .table_id(table_id) \
            .user_id_type("user_id") \
            .page_token(page_token) \
            .page_size(30) \
            .request_body(SearchAppTableRecordRequestBody.builder()
                .field_names(["用户姓名", "理论出勤时长"])
                .view_id(view_id)
                .filter(FilterInfo.builder()
                        .conjunction("and")
                        .conditions([])
                        .build()
                )
                .build()) \
            .build()

        table_records_res = client.bitable.v1.app_table_record.search(table_records_req)
        if not table_records_res.success():
            lark.logger.error(
                f"client.bitable.v1.app_table_record.search failed, code: {table_records_res.code}, msg: {table_records_res.msg}, log_id: {table_records_res.get_log_id()}, resp: \n{json.dumps(json.loads(table_records_res.raw.content), indent=4, ensure_ascii=False)}")
            break

        if table_records_res.data and table_records_res.data.items:
            for item in table_records_res.data.items:
                fields = item.fields
                if fields:
                    name = fields.get("用户姓名")
                    theoretical_hours = fields.get("理论出勤时长")

                    if isinstance(name, list) and len(name) > 0 and isinstance(name[0], dict):
                        name = name[0].get("text", "")
                    if theoretical_hours is None:
                        lark.logger.warning(f"{name} did not set theoretical hours, set to 0 hours...")
                        theoretical_hours = 0.0
                    else:
                        try:
                            theoretical_hours = float(theoretical_hours)
                        except (TypeError, ValueError):
                            lark.logger.error(f"failed to get theoretical of {name}, it shows that {theoretical_hours} but not a number，set to 0 hours...")
                            theoretical_hours = 0.0

                    if name:
                        theoretical_hours_map[name] = theoretical_hours

        has_more = table_records_res.data.has_more
        page_token = table_records_res.data.page_token if has_more else ""

    lark.logger.debug(f"获取到 {len(theoretical_hours_map)} 条理论出勤时长数据")
    return theoretical_hours_map

def select_less_attendance_users(user_datas: list[UserStatsData], theoretical_hours_dict: dict) -> list[dict]:
    """
    select and save less-attendance users
    Args:
        user_datas(list): user datas
        theoretical_hours_dict(dict): theoretical hours dict
    Return:
        the datas about less-attendance users as a list[dict]
    """
    # calculate the attendance duration(hours) of every single user
    """ 
    NOTE(siyiya):  dict[user_id, diff hours], diff hours = actual hours - theoretical hours
    if diff hours >= 0.0, that means this user is safe (LMAO), or he/she is in danger (ugh)
    you need to set various thresholds according to different punishments
    """
    records: list[dict] = []

    for user_data in user_datas:
        user_id: str = user_data.user_id
        user_name: str = ""
        actual_hours: float = 0.0
        theoretical_hours: float = 0.0

        for data_cell in user_data.datas:
            if data_cell.code == ACTUAL_DURATION_CODE and data_cell.duration_num is not None:
                try:
                    actual_hours = float(data_cell.duration_num.hour)
                except (TypeError, ValueError):
                    lark.logger.warning(f"can not get {user_id}'s actual duration: {data_cell.duration_num}")
                    actual_hours = 0.0

            # now it's unabled to set theoretical hours directly for each user, so we get theoretical hours from existed table in another approach
            # elif data_cell.code == THEORETICAL_DURATION_CODE and data_cell.duration_num is not None:
            #     try:
            #         theoretical_hours = float(data_cell.duration_num.hour)
            #     except (TypeError, ValueError):
            #         lark.logger.warning(f"can not get {user_id}'s theoretical duration: {data_cell.duration_num}")
            #         theoretical_hours = 0.0

            elif data_cell.title == "姓名" and data_cell.value:
                user_name = data_cell.value

        if user_name and user_name in theoretical_hours_dict:
            theoretical_hours = theoretical_hours_dict[user_name]
            lark.logger.debug(f"user name: {user_name}, its theoretical hours: {theoretical_hours}")

        hr_diff = actual_hours - theoretical_hours

        if hr_diff < 0.0:
            records.append({
                "user_id": user_id,
                "name": user_name,
                "actual_hours": actual_hours,
                "theoretical_hours": theoretical_hours,
                "difference": hr_diff
            })

    return records

def search_all_table_names(client: lark.Client, app_token: str) -> list[str]:
    """
        search all table names
        Args:
            client: lark client
            app_token: app token
        Return:
            list of table names
    """
    table_names: list[str] = []
    page_token: str = ""
    has_more: bool = True

    while has_more:
        req: ListAppTableRequest = ListAppTableRequest.builder() \
            .app_token(app_token) \
            .page_token(page_token) \
            .page_size(30) \
            .build()

        res: ListAppTableResponse = client.bitable.v1.app_table.list(req)
        if not res.success():
            lark.logger.error(
                f"client.bitable.v1.app_table.list failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
            break

        table_names.extend([item.name for item in res.data.items])
        has_more = res.data.has_more
        page_token = res.data.page_token if has_more else ""

    return table_names

def add_records_to_table(client: lark.Client, app_token: str, table_id: str, records: list) -> None:
    """
        add records to table and add to bitable
        Args:
            client: lark client
            app_token: app token
            table_id: table id
            records: attendance records
    """
    record_bodies = []

    for record in records:
        record_bodies.append(
            AppTableRecord.builder()
            .fields({
                "用户ID": lark.JSON.marshal(record["user_id"], indent=4).strip('"'),  # delete "
                "用户姓名": lark.JSON.marshal(record["name"], indent=4).strip('"'),    # delete "
                "实际出勤时长": record["actual_hours"],
                "理论出勤时长": record["theoretical_hours"],
                "时长差": record["difference"],
            })
            .build()
        )

    req = BatchCreateAppTableRecordRequest.builder() \
        .app_token(app_token) \
        .table_id(table_id) \
        .request_body(BatchCreateAppTableRecordRequestBody.builder()
                      .records(record_bodies)
                      .build()) \
        .build()

    res = client.bitable.v1.app_table_record.batch_create(req)

    if not res.success():
        lark.logger.error(
            f"client.bitable.v1.app_table.patch failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
        return

    lark.logger.debug(lark.JSON.marshal(res.data, indent=4))

def send_app_feed_card(client: lark.Client, user_ids: list[str]) -> None:
    """
    send app feed card to notice sensitively
    Args:
        client: lark client
        user_ids(list[str]): user ids who need to notice
    """
    request: CreateAppFeedCardRequest = CreateAppFeedCardRequest.builder() \
        .user_id_type("user_id") \
        .request_body(CreateAppFeedCardRequestBody.builder()
                      .app_feed_card(OpenAppFeedCard.builder()
                                     .title("你少勤了！")
                                     .preview("赶紧去群里看看少勤数据吧！")
                                     .status_label(OpenFeedStatusLabel.builder()
                                                   .text("不考勤就捣蛋")
                                                   .type("primary")
                                                   .build())
                                     .link(OpenAppFeedLink.builder()
                                           .link("https://www.feishu.cn/")
                                           .build())
                                     .time_sensitive(False)
                                     .notify(AppFeedNotify.builder()
                                             .close_notify(True)
                                             .custom_sound_text("赶紧去群里看看少勤数据吧！")
                                             .with_custom_sound(True)
                                             .build())
                                     .build())
                      .user_ids(user_ids)
                      .build()) \
        .build()

    res: CreateAppFeedCardResponse = client.im.v2.app_feed_card.create(request)
    if not res.success():
        lark.logger.error(
            f"client.im.v2.app_feed_card.create failed, code: {res.code}, msg: {res.msg}, log_id: {res.get_log_id()}, resp: \n{json.dumps(json.loads(res.raw.content), indent=4, ensure_ascii=False)}")
        return

def process_less_attendance_data(query_date: str, chat_id: str):
    """
    process less_attendance data
    Args:
        query_date(string): query date
        chat_id(string): chat id
    """
    res_content: str = ""
    try:
        # get dates of specific month
        query_dates = get_query_month(query_date)
        start_query_date = query_dates[0]
        end_query_date = query_dates[1]
        lark.logger.info(
            "start_query_date: " + start_query_date.strftime("%Y%m%d") + " end_query_date: " + end_query_date.strftime(
                "%Y%m%d"))

        # judge year and month
        current_date = datetime.datetime.now()
        if start_query_date.year > current_date.year or (
                start_query_date.year == current_date.year and start_query_date.month > current_date.month
        ):
            content = json.dumps(
                {
                    "text": "查询年月不允许超过现在的哦~",
                }
            )
            send_message("chat_id", chat_id, "text", content)
            return

        # get attendance group id
        group_ids: list[str] = get_attendance_group_id(client, attendance_group_name)
        if not group_ids:
            lark.logger.error(f"can not find group_ids, please check attendance_group_name")
            return

        # get user ids
        user_ids: list[str] = get_user_ids(client, group_ids[0])
        if not user_ids:
            lark.logger.error(f"can not find user_ids, please check group_id")
            return

        # get monthly user datas
        attendance_datas: list[UserStatsData] = get_monthly_user_datas(client,
                                                                       user_ids,
                                                                       admin_user_id,
                                                                       start_query_date,
                                                                       end_query_date)
        if not attendance_datas:
            lark.logger.error(f"can not find attendance_datas")
            return

        # get theoretical hours from specific table
        theoretical_hours_dict: dict = get_theoretical_hours_dict(client, app_token, theoretical_hours_setting_table_id,
                                                                  theoretical_hours_setting_view_id)
        if not theoretical_hours_dict:
            lark.logger.error(f"can not find theoretical_hours_dict")
            return

        # select less-attendance users
        less_attendance_records: list[dict] = select_less_attendance_users(attendance_datas, theoretical_hours_dict)

        less_attendance_ids: list[str] = []
        for record in less_attendance_records:
            less_attendance_ids.append(record["user_id"])

        lark.logger.debug("less-attendance ids:\n" + lark.JSON.marshal(less_attendance_ids, indent=4)
                          + "\n less-attendance number: " + str(len(less_attendance_ids)) + "/" + str(len(user_ids)))

        # the specific month has less-attendance users
        if len(less_attendance_ids) != 0:
            table_name = str(start_query_date.year) + "年" + str(start_query_date.month) + "月打卡时长差数据表"

            # do not create app table repeatedly
            history_table_names = search_all_table_names(client, app_token)
            if table_name in history_table_names:
                res_content = f"已经创建过" + str(start_query_date.year) + "年" + str(
                    start_query_date.month) + "月的少勤数据表了，请前往云文档 -> 考勤文件夹 -> 醒狮少勤数据中查看"

            else:
                # if you want to create a new bitable, use it, but it will create many times!
                # app_token = create_bitable(client, folder_token)
                if app_token:
                    table_id = create_table(client, app_token, datasheet_fields, table_name)
                    if table_id:
                        add_records_to_table(client, app_token, table_id, less_attendance_records)
                        res_content = str(start_query_date.year) + "年" + str(
                            start_query_date.month) + "月的少勤数据表已创建完毕，请前往云文档 -> 考勤文件夹 -> 醒狮少勤数据中查看"
                        send_app_feed_card(client, less_attendance_ids)

                    else:
                        content = json.dumps(
                            {
                                "text": "无法添加数据到指定数据表",
                            }
                        )
                        send_message("chat_id", chat_id, "text", content)
                        return

                else:
                    content = json.dumps(
                        {
                            "text": "缺少多维表格的APP_TOKEN",
                        }
                    )
                    send_message("chat_id", chat_id, "text", content)
                    return

        # the specific month has no less-attendance user
        else:
            lark.logger.info("last month has no less-attendance user!")
            res_content = "恭喜！上个月没有人少勤！是个平安月！:>"

        # send content in JSON way
        content = json.dumps(
            {
                "type": "template",
                "data": {
                    "template_id": attendance_sending_card_id,
                    "template_variable": {
                        "query_month": str(start_query_date.year) + "年" + str(start_query_date.month) + "月",
                        "less_attendance_num": len(less_attendance_ids),
                        "res_content": res_content,
                    },
                },
            }
        )
        send_message("chat_id", chat_id, "interactive", content)

    except Exception as e:
        lark.logger.error(f"fail to process less-attendance data: {str(e)}")

def p2p_chat_send_callback(data: lark.im.v1.P2ImChatAccessEventBotP2pChatEnteredV1) -> None:
    """
        p2p chat send callback
        Args:
            data: p2p chat data
    """
    # we need distinct, or it will send message repeatedly
    # reference API: https://s.apifox.cn/apidoc/docs-site/532425/doc-1940243#v10-%E7%89%88%E6%9C%AC%E4%BA%8B%E4%BB%B6%E7%BB%93%E6%9E%84
    if data.header.event_id in enter_event_ids:
        return

    enter_event_ids.add(data.header.event_id)

    content = json.dumps({
        "text": f"你好，这里是“不考勤就捣蛋”机器人，想得到指定月份的少勤数据请去工作群@我并输入“统计少勤数据”获取~"
    })
    send_message("chat_id",data.event.chat_id, "text", content)

def group_chat_receive_callback(data: P2ImMessageReceiveV1) -> None:
    """
        group chat process data callback while user enter specific thing
        Args:
            data: group chat data
    """
    if data.header.event_id in receive_event_ids:
        return

    receive_event_ids.add(data.header.event_id)

    res_content: str = ""
    message_content = json.loads(data.event.message.content)
    user_input_text = message_content.get("text", "")
    if "统计少勤数据" in user_input_text:
        res_content = json.dumps(
            {
                "type": "template",
                "data": {
                    "template_id": attendance_setting_card_id,
                },
            }
        )
        send_message("chat_id",data.event.message.chat_id,"interactive", res_content)

    else:
        res_content = json.dumps({
            "text": f"无法识别指令哦，请输入“统计少勤数据”"
        })
        send_message("chat_id",data.event.message.chat_id,"text", res_content)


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
    query_date: str = ""

    # get specific value from form value dict
    # reference: https://open.feishu.cn/document/feishu-cards/card-callback-communication#4bcfdf47
    if action.form_value:
        input_values = action.form_value
        if "DatePicker_mdvrunlrgyp" in input_values:
            query_date = input_values["DatePicker_mdvrunlrgyp"]

    if not action.value:
        lark.logger.error("action.value is None")
        return None

    if action.value["action"] == "attendance_submit":
        thread_pool.submit(process_less_attendance_data, query_date, data.event.context.open_chat_id)
        content = {
            "toast": {
                "type": "info",
                "content": "正在处理少勤数据中，请稍后...",
                "i18n": {"zh_cn": "正在处理少勤数据中，请稍后...","en_us": "wait a moment, less-attendance records are processing..."},
            },
            "card": {
                "type": "template",
                "data": {
                    "template_id": attendance_processing_card_id,
                }
            }
        }
        return P2CardActionTriggerResponse(content)

    elif action.value["action"] == "attendance_cancel":
        content = {
            "toast": {
                "type": "info",
                "content": "已取消本次的少勤查询~",
                "i18n": {"zh_cn": "已取消本次的少勤查询~", "en_us": "this attendance querying has been cancelled~"},
            },
            "card": {
                "type": "template",
                "data": {
                    "template_id": attendance_setting_cancel_card_id,
                }
            }
        }
        return P2CardActionTriggerResponse(content)

    else:
        return P2CardActionTriggerResponse({})

event_handler = (
    lark.EventDispatcherHandler.builder(encrypt_key, verification_token)
    .register_p2_im_chat_access_event_bot_p2p_chat_entered_v1(p2p_chat_send_callback)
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
        thread_pool.shutdown(wait=True)
        lark.logger.info("attendance robot has been shut down")

if __name__ == "__main__":
    main()
