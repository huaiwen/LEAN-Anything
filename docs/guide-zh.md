# 使用 LEAN-Anything

## 把自己的规则文件转成 Lean

在项目目录运行 `python -m pip install '.[pdf]'`。设置 `LEAN_ANYTHING_MODEL` 和 `LEAN_ANYTHING_BASE_URL`，使用需要认证的服务时设置 `LEAN_ANYTHING_API_KEY`。默认服务地址为 OpenAI 的 v1 端点。模型服务需要支持 Chat Completions 和 JSON 文本输出。

```bash
lean-anything formalize 管理办法.pdf 实施细则.docx -o out/rules
```

打开 `out/rules/Rules.lean` 查看该文件使用的类型与定义。例如，时间可以定义为自然数上的工作日索引，权限可以定义为主体、行为、时刻上的关系。原文如何定义工作日、哪一类主体有权作出决定、哪些例外优先，都应在条款映射和假设中体现。每份文件保留内容哈希，每条映射记录原文引文、位置和对应 Lean 符号。

## 查询跨文件关系

```bash
docker build -f Dockerfile.checker -t lean-anything-checker:4.19.0 .
lean-anything audit out/rules -o out/interactions
lean-anything ask out/rules --question '两个条款同时适用时，能否找到满足全部要求的处理方案？' -o out/question
```

也可以直接执行 `lean-anything analyze 管理办法.pdf 实施细则.docx -o out/analysis`，一次生成规范、候选命题和证明。分析普通原文和提问需要模型。重放已保存的原生模型与证明使用 `replay`。指定 `--checker none` 可以单独导出并查看项目。

优先检查 `report.json` 中每个命题的 `statement`、`uses`、`status`。对照 `model.json` 中的 `coverage`、`assumptions` 复核语义。失败的证明保留诊断。在线推理可根据 Lean 报错再尝试一次证明同一个命题。

## 从三个例子复现

| 例子 | 要检查的问题 | 命令 |
| --- | --- | --- |
| 两份评审标准（虚构） | 是否存在一个策略可以同时遵守两份标准？任意优先事项集合是否都满足蕴含关系？ | `lean-anything replay examples/native --checker local -o out/native` |
| 《民法典》第十七条 | 已满 18 周岁时，模型是否必然将该自然人分类为成年人？ | `lean-anything ask examples/civil-code/model.json --query examples/civil-code/query.json -o out/age` |
| RFC 9110 §15.3.5 | “204 响应必须包含内容”能否被符合规范的响应推翻？ | `lean-anything ask examples/http/model.json --query examples/http/query.json -o out/http` |

使用 `lean-anything replay examples/civil-code/native --checker local -o out/age-unbounded` 可证明任意自然数年龄恰好落入一类。将示例路径换为 `examples/http/native` 可证明所有符合模型的 204 响应均无尾部字段，并构造一个满足该条款的响应。

《民法典》示例保留两句原文及各自对应的年龄条件。HTTP 示例保留规范引文，把消息体、尾部字段以及尚未建模的报文边界逐项记录。[《民法典》官方文本](https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/bgt/art/2023/art_60fb3863b7364b759123a42d1df568ca.html) · [RFC 9110 §15.3.5](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.5)

## 对有限决策空间穷举

```bash
lean-anything formalize-finite 规则A.md 规则B.md -o out/finite.json
lean-anything audit out/finite.json -o out/finite-audit
```

`examples/review/model.json` 给出了完整格式。输入和输出字段可取布尔值、枚举值或整数。用 `when` 描述适用条件，用 `must` 描述履行要求，用 `scope` 明确总体范围。程序枚举该范围内的全部输入和输出。规模上限为 50,000 个组合。原生 Lean 路径可以表达无限域上的命题。

有限模式分别生成适用条件相交、适用条件互斥、规则细化、成对冲突、多条款共同不可满足、不可达、覆盖空白等命题。报告中的 `case` 是触发结论的一个见证。若每个输入都存在合规决策，程序会生成覆盖全域的 `jointly_feasible` 定理。

## 接入其他文件格式

文本 reader 接受任意扩展名的 UTF-8 文本。HTML 按文本块、Word 按正文段落、PDF 按带文本层的页读取。扫描件可先 OCR，再输入识别文本。自定义解析器可以将版面、表格、公式及条文编号映射为段落位置。命令行可通过 `--reader mypackage.readers:my_reader` 使用已安装的解析器。Python 接口接受 `formalize(paths, reader=my_reader)`，reader 返回以下结构，每个 passage ID 全局唯一。

```python
[{"file": "standard.pdf", "sha256": digest, "passages": [
    {"id": "d1p1", "location": "page 4, table 2, row 3", "text": extracted_text}
]}]
```
