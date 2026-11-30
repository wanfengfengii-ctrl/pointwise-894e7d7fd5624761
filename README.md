# 社区自然馆实收叠图台

自然馆在开馆前用分格图校样。制图员从标本登记册和纸格草图录入底图与观察片。发行员指定修订号，阅图台逐件点收。校样员按实收原号打开固定叠图，从实际可见的格位选择标本。带教员按正式领件号查证标本、原图和供物图件。

## 启动

需要 Python 3.11 标准库。用项目目录以外的工作目录保存两份 SQLite 库。

```sh
STATE=$(mktemp -d)
python3 -B -m reader.server --source "$STATE/source.sqlite3" --reader "$STATE/reader.sqlite3" --sample samples/workday.json
```

浏览器打开 `http://127.0.0.1:8000/`。原稿表单每行接受 `行,列,格况[,标本号]`。`samples/workday.json` 给出两份可直接录入的纸格稿，`samples/reissue.json` 给出观察片新版。样例导入只登记图框和标本，图稿及后续记录由实际操作产生。每个样例字典版本只应用一次。再次启动保留字典修改及删除。保存后的修订带有当时的图框和所用标本快照。

发行时指定修订原号。复制发行件到点收表单，随后按原号配对。首页可以停用本进程的原稿及发行入口。也可关闭进程，再只用 `--reader "$STATE/reader.sqlite3" --offline` 启动。原稿停用后，实收图、固定对、选择、确认及历史回执可继续办理。源库和阅图库必须使用不同路径。

## 格况与固定出处

行列从 1 起算，按行再按列显示。图框每边为 1–40 格。配对要求两个实收图件有同一图框身份和相同行列范围，且顺序为底图、观察片。底图允许图形和留白，未填格为留白。观察片允许 `transparent`、`opaque`、`specimen`，未填格为透明。`specimen` 行必须带标本号，其余格况不带标本号。格位必须唯一。

观察片图形由本片供物。不透明留白挡住底图且不可选。透明孔露出同格底图，底图若为空仍不可选。网页用不同背景区分遮挡与露空。可选图格可用指针点击。键盘用 Tab 移到图下的逐格清单，再按 Enter。一个标本若有多个露出格，每处都有自己的操作。多开页面时各表单保留原对号和原格。

确认按表单的固定对及格位重新核定。遮挡格、露空格、越界格均无回执。每次合法确认各写一份正式回执。回执含固定对、格位、原标本、两件原号和实际供物件。新版另发行、另配对。旧对及原号回执继续按原材料读取。

## HTTP 接口

写请求使用 `application/x-www-form-urlencoded`。`Accept: application/json` 让保存、发行、点收、建对、正式确认及回执查询返回 JSON。阅图和选择返回 HTML。首页提供这些操作的表单。

| 方法与路径 | 字段 | 结果 |
|---|---|---|
| `GET /drafts/new` | 无 | 草图编辑页和可用字典 |
| `POST /save` | `frame_id`, `layer`, `cells` | 201，`revision_id`，图稿类型为 `base` 或 `overlay` |
| `POST /issue` | `revision_id` | 201，`edition_id`, `revision_id`, `bundle` |
| `GET /issued` | `edition_id` | 200，原发行件，字段同上 |
| `POST /intake` | `bundle` | 200，`edition_id`，完好重投保留原号 |
| `POST /pair` | `base_id`, `overlay_id` | 201，`pair_id`, `base_id`, `overlay_id` |
| `GET /single` | `edition_id` | 200，单层实收图 HTML |
| `GET /view` | `pair_id` | 200，固定叠图 HTML |
| `POST /select` | `pair_id`, `row`, `column` | 200，拟领确认 HTML |
| `POST /confirm` | `pair_id`, `row`, `column` | 201，正式回执 |
| `GET /receipt` | `receipt_id` | 200，原回执 |
| `POST /source/stop` | 无 | 200，停用本进程的制图及发行入口 |

回执 JSON 字段为 `receipt_id`, `pair_id`, `row`, `column`, `specimen_id`, `base_id`, `overlay_id`, `source_id`。无效业务输入为 422，未知修订、发行件、单层实收件、固定对或回执为 404。建对时未实收的引用为 422。无可选物的合法格位提交选物时，返回 422 并保留对应阅图页。JSON 错误有 `error` 字段。停源后访问原稿、发行入口返回 503。

发行封装使用版本 1 JSON。`body` 含原号、修订号、类型、图框、覆盖内容及所用标本快照。覆盖里的 `marks` 为 `[行,列,标本号]`，`blocks` 为观察片的 `[行,列]` 阻挡格。其余格按本件类型的缺省格况解释。`sha256` 为 `body` 的 UTF-8 JSON 摘要，采用键排序、无额外分隔空白和原样 Unicode。点收核验本次材料，同一原号不能改绑到另一内容。摘要用于完整性校验。

## 回归和演示

```sh
python3 -B check_project.py
python3 -B -m unittest discover
python3 -B -m reader.server --demo
```

`check_project.py` 由运行平台提供。完整回归运行真实环回 HTTP、表单和临时 SQLite 库，覆盖编号固定、停源继续办理、重复点收、不同类型的无效请求、无效领件零写入和进程重开。手算样例中，底图第一行三格均为银杏叶，观察片第一行依次为透明、遮挡、苔藓。第一格应领底图银杏叶，第二格不可领，第三格应领观察片苔藓。演示实际办理并读取旧回执，再用新版建立新对。
