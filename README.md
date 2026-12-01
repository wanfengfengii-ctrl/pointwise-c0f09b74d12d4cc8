# 社区定格动画教室工作台

美术员把纸面分镜录入有限色板的方格画板。助教编排共享原画和持帧，老师逐拍检查变化后签出看片，晚班按看片号领取网页或打印页。需要 Python 3.11 和随附的 SQLite 标准库。

```sh
python3 -B -m release.app init --db classroom.sqlite3
python3 -B -m release.app serve --db classroom.sqlite3 --port 8080
```

浏览器打开 `http://127.0.0.1:8080/`。首页可创建源画和镜头、选择规格、进入工作谱和查阅签出历史。样例镜头 `lesson` 起初是蓝、蓝、红三拍，首拍无前驱，随后变化数为 0、1。`empty` 可演练空谱。初始化写入一个完整样例批次。重跑初始化或重启服务保留源画修改、工作谱、预览和看片。

## 浏览器办理

1. 在首页选择画板，查看尺寸和允许色号，或按该规格建立源画。`desk` 和 `same` 尺寸相同，色板不同。
2. 打开源画编辑页。单格可用坐标和色板下拉框录入。批量区每行写 `x,y,色号`，如 `0,0,blue`。`0,0,` 表示清空。两处同时填写时先应用单格，再按批量行序应用。
3. 保存后按链接查看原画的固定修订。坐标从零起，x 是列，y 是行。历史记录显示每格最后一次录入修订和行序，未曾录入的格没有出处。重复坐标逐条留账，画面采用末条。
4. 在工作谱按当前拍号指定起插位置。长度为 L 时可插在第 1 至 L+1 位。持帧数包含首拍。各拍稳定号不同，画格可以共享。按行上的移除按钮只移除该拍，其他稳定号继续有效。
5. 从工作谱打开新预览，沿拍号链接审看。每拍显示完整画面、稳定号和原稿修订号。相邻变化数只计算不同颜色或空白的坐标。同色重设推进原画修订，不增加画面变化数。
6. 提交当前审过的预览。自预览以来工作谱或任一引用原画修订变动，须重新审看。现行空预览可翻阅，不能签出。
7. 保存所获看片号。首页历史及看片网页可按原号打开。打印页从同一份档案取图，可用浏览器打印。后来改稿或改谱后，旧号仍显示签出时的拍序、颜色和源修订。

## HTTP 接口

浏览器路径返回 HTML。下表路径加 `/api` 前缀时使用 JSON，打印页使用 HTML。JSON 写请求使用 `Content-Type: application/json`。浏览器表单成功后以 303 跳转。JSON 创建源画、保存修订、创建镜头和签片返回 201，改谱及读取返回 200。

| 方法与路径 | 参数或结果 |
| --- | --- |
| GET `/boards/{board}` | 固定 `width`、`height`，JSON 的 `palette.colors` 为色号到显示色映射 |
| POST `/frames` | `id`、`board_id`，建立空白源画 |
| GET `/frames/{frame}` | 浏览器编辑页，JSON 返回 `frame` 和当前 `revision` |
| POST `/frames/{frame}/paint` | `parent` 和 `edits`，每个编辑有 `x`、`y`、`color`，JSON 的 `null` 表示清空 |
| GET `/frames/{frame}/revisions/{revision}` | 固定行序 `grid` 和有录入的 `origins` |
| POST `/shots` | `id`、`board_id`，建立空谱 |
| GET `/shots/{shot}` | 工作谱，JSON 返回 `shot` 和 `sheet` |
| POST `/shots/{shot}/edit` | `sheet` 与 `action`。`insert` 再给 `at`、`frame_id` 和可选 `count`，默认为 1。`remove` 再给 `exposure_id` |
| GET `/shots/{shot}/preview` | 生成新预览。JSON 返回 `preview` 和有序 `beats` |
| GET `/shots/{shot}/preview/{preview}` | 按号复翻固定预览 |
| POST `/shots/{shot}/approve` | `preview`，成功返回固定 V1 看片 |
| GET `/copies` | 按看片号递增排列的签出历史 |
| GET `/copies/{copy}` | 按号领取。JSON 含 `version: 1`、`shot_id`、`board_id`、`preview_id` 和签出时的 `beats` |
| GET `/copies/{copy}/print` | 浏览器打印页 |

源画号和镜头号可用 1 至 48 位 ASCII 字母、数字、下划线或连字符，以字母或数字开头。资源不存在或历史号配错归属时返回 404，页面依据过期或新建号重复时返回 409，输入无效时返回 422。签片先核对当前谱与全部共享源依据，再判断现行谱是否为空。错误不产生新的修订、工作谱或看片。HTTP 请求正文上限为 128 KiB。

## 回归与演示

```sh
python3 -B check_project.py
python3 -B -m unittest discover -s tests -t .
python3 -B -m samples.requests
```

`check_project.py` 是平台物化时提供的完整回归入口。演示使用临时库和回环 HTTP，从两个窗口取得独立的旧页，展示源稿改动、旧页退回、有效重审签出和重开按号领取。演示在断言后输出一行 `POINTWISE_SCENARIO`，包含实际逐拍计算和按号领取结果。各命令失败时返回非零状态。

## 逐格试映接口

从 `/copies/{copy}` 办理试映。选幅号使用该固定看片里的 `exposure_id`。起幅、原目标和允许经过的拍位共同构成本场可用画面，改投也在这组拍位中选。画面相同的不同拍位仍保留各自的拍位号。起幅须与实屏相符，不符返回 409。单屏一次只办一场，签出后可开下一场。

| 方法与路径 | 输入与结果 |
| --- | --- |
| POST `/copies/{copy}/trials` | `start`、`target` 和 `allowed`。前两个是拍位号，`allowed` 是允许经过的额外拍位号列表，可空。网页表单用一个逗号分隔的字段。JSON 成功返回 201 和试映状态 |
| GET `/trials/{trial}` | 查看试映状态，查看本身不写屏 |
| POST `/trials/{trial}/advance` | 带当前 `intent`，可推进一个新格写入或核回失答。JSON 成功返回 200 和试映状态 |
| POST `/trials/{trial}/retarget` | 带当前 `intent` 与新的 `target`，签出前可改投一次。JSON 成功返回 200 和试映状态 |
| POST `/trials/{trial}/seal` | 带当前 `intent` 签出，JSON 成功返回 201 和实显签件 |
| GET `/trial-copies/{receipt}` | 按号领取实显签件 |

这些路径同样以 `/api` 前缀区分 JSON。网页办理成功后以 303 转到对应的试映页或签件页。试映状态含 `id`、`copy_id`、`start`、当前 `target`、选定拍位号列表 `selected`、当前目标的凭据 `intent`、`status` 及最后已确认的行序画面 `confirmed_grid`。`intent` 为正整数，改投后变更。持旧凭据推进返回 409 且不写屏。`status` 用 `moving`、`pending`、`arrived`、`sealed` 表示换画中、待核、已到达、已签出。试映页呈现相同的目标和已确认实屏。结果未明时显示待核，旧令已经确定不会落屏或已经核明其实际结果后，可按实际画面继续。

签件 JSON 含 `id`、`trial_id`、`copy_id`、`start`、签出时的 `target`、`selected` 和实际出现顺序 `steps`。`steps` 每项含行序 `grid` 和实步依据 `step_id`。首项为起屏，`step_id` 为 `null`。后续实步有可区分的非空字符串依据。屏幕返回曾显示过的画面时应再记一次。签件网页显示同一顺序和出处。

## 试映样例与屏端

屏端用独立的 SQLite 库模拟逐格屏，工作台通过 `CLASSROOM_TRIAL_SCREEN_URL` 获得屏端地址。屏端默认种一幅蓝白起屏，`--initial` 可设首建时的行序色号数组。库已存在时仍读原实屏。

```sh
python3 -B -m release.trial_screen --db screen.sqlite3 --port 8081
CLASSROOM_TRIAL_SCREEN_URL=http://127.0.0.1:8081 python3 -B -m release.app serve --db classroom.sqlite3 --port 8080
```

屏桩的 `GET /screen` 返回 `{grid}`。`POST /cell` 收零基行序 `index` 与 `color`，`null` 表示清空，成功返回实际 `{grid}`。这是可扩展的屏端数据面，当前只提供格写和读回。

以 `--lab` 启动才可使用实验端口。`POST /lab/arm` 收 `{"mode":"before"}` 或 `{"mode":"after"}`，使下一次 `/cell` 失答。`before` 扣留完整写令，直到 `POST /lab/release` 送达屏端正常办理入口。`after` 在实际办理后断开响应。`GET /lab/state` 可看扣留情况及从起屏开始的实际画面序列。实验端口仅供外部演练对照，普通工作台可连接未开启实验端口的屏端。

`python3 -B -m samples.trial_requests` 通过原有业务入口签出蓝白、绿白、绿红，并核对屏桩在上述两个截点的实屏和重开读回。只选蓝白和绿红办试映应返回 422 且无新格写。把绿白也选入后可以换画。若左格换色失答时改投蓝白，仍能晚到的写令必须结清后才能宣布到达。绿白若实际出现，应留在签件中。关闭并重开工作台及屏端后，可继续办理并按原号领取签件。

`.pointwise-runtime.json` 的 `start` 在回环地址启动工作台，`readiness_path` 用于确认服务可访问。实现试映后，保留原回归并让 `verify` 核验实际试映办理，让 `demo` 展示从选幅到签件领取的过程。
