# Báo cáo Lab Day 17 — Agent Knowledge Base

**Họ tên:** Nguyễn Tuấn Hiếu · **MSSV:** 2A202603374  
**Provider / model:** `LLM_PROVIDER=openai`, `MODEL_STRONG=gpt-5.4-mini`, `MODEL_FAST=gpt-5.4-nano`.

## 0. Đọc repo

- Các hệ RAG dùng chung `generate()`, model strong, prompt và bộ 25 câu hỏi; chỉ khác cách xây dựng context. Closed-book là baseline không truy hồi, có prompt riêng. `run_one()` đo chi phí hệ thống, loại chi phí judge. Token được lưu theo thread bằng `threading.local()` và cộng vào bộ đếm thread gọi qua `_merge()` trong `imap()`.
- Metadata gồm slug, URL, title, section, prev/next, links, symbols và Markdown. `prev/next` mô tả thứ tự trang (graph dùng NEXT); `links` phục vụ follow_links và LINKS_TO; `symbols` tạo MENTIONS, MEMBER_OF và hỗ trợ seed theo tên API.
- Bộ câu hỏi: single_hop (13), multi_hop (4), cross_component (3), aggregation (2), conflict (1), unanswerable (2). Dự đoán theo thiết kế: flat dễ thiếu chứng cứ ở multi_hop, cross_component và conflict; đối chiếu ở mục 7 (dự đoán hồi cứu, không có log ghi trước benchmark).

## 1. Khám phá corpus

| Section | Số trang | Section | Số trang |
|---|---:|---|---:|
| timeline-js | 24 | timeline-react | 21 |
| examples | 13 | features | 12 |
| installing | 10 | basics | 8 |
| best-practices | 7 | integrations | 6 |
| about | 5 | graph-nexus | 3 |
| site | 1 | **Tổng** | **110** |

Dài nhất: `graph-nexus-timeline-js-api` (41.246 ký tự); ngắn nhất: `examples-teammessages` (105). Phát hiện 16 ánh xạ trang gần trùng (Jaccard 5-word shingles ≥ 0,5, khác section). Symbol phổ biến: Chart.load (12 trang), Chart.layout (10), Chart.foreground (8), Graph.neighbours và Chart.merge (6).

Các trang Timeline JS/React gần trùng dễ chiếm nhiều vị trí top-k. Thông tin về một tính năng có thể nằm ở nhiều trang, như PDF Export, Security và Third-party Libraries (q11), thậm chí mâu thuẫn. Trang API dài cũng dễ bị cắt mất ngữ cảnh khi dùng cửa sổ cố định.

## 2. Chunking, BM25, flat RAG

Đo lại offline bằng BM25 top-6; số liệu là số trang gold tìm được/tổng số gold. Trong bảng, `graph-nexus-` được lược khỏi slug để tiết kiệm diện tích.

| Câu | Gold page (slug rút gọn) | Fixed | Heading |
|---|---|---:|---:|
| q01 | integrations-webgl | 1/1 | 1/1 |
| q06 | features-self-links; features-graph-centrality | 2/2 | 2/2 |
| q09 | basics-map-mode; basics-combos | 1/2 | 1/2 |
| q11 | features-pdf-export; about-security; integrations-third-party-libraries | 2/3 | 3/3 |
| q14 | timeline-react-migration; timeline-js-migration | 2/2 | 2/2 |
| q18 | about-deprecation-process; installing-upgrading | 1/2 | 1/2 |

Trên 23 câu có gold, heading cải thiện q11; các câu còn lại có số gold tìm được bằng fixed. Breadcrumb giữ tên trang và đường dẫn section trong từng chunk, giúp truy hồi đoạn ngắn vẫn có chủ đề. Tokenizer tách dotted names và camelCase, ví dụ GraphNexus.webGLSupport thành graphnexus, webglsupport, web, gl, support, giúp khớp truy vấn API chính xác lẫn từ thành phần.

## 3. Agentic loop

Trace benchmark khôi phục từ cache; thêm câu chẩn đoán Chart Export theo kết quả người thực hiện cung cấp:

| Câu | Bước | Hành động | Dừng vì |
|---|---:|---|---|
| q01 | 1 | answer | Đủ bằng chứng |
| Chart Export (chẩn đoán) | 2 | follow_links → follow_links | Lần 2 không thêm evidence; sufficient=False |
| q24 | 3 | search → search → search | Không thêm evidence; trả lời ngoài phạm vi |

Câu chẩn đoán Chart Export có chỉ định công cụ `follow_links`, không thuộc 25 câu benchmark; trace do người thực hiện cung cấp, chưa có log độc lập trong ZIP. Agentic trung bình 2,5 calls so với flat 1,0 (+1,5); token vào/ra 2.417/154 so với 1.004/57 (+1.413/+97). Latency tăng từ 1,82 lên 4,33 s, accuracy giảm từ 98% xuống 96%; q07 tìm thêm nhưng chỉ đạt 0,5.

## 4. Compiled wiki

Dòng nguyên văn từ `data/wiki/export.md`:

> CONFLICT: PDF export needs no dependency because the PDF writer is built into Nexus [graph-nexus-features-pdf-export] vs PDF export uses PDFKit as an additional library and can also use SVG-to-PDFKit as an additional library [graph-nexus-integrations-third-party-libraries].

Đối chiếu `data/raw/`: mục Dependencies của PDF Export ghi writer tích hợp sẵn, không cần cài thêm; Third-party Libraries ghi dùng PDFKit, có thể dùng SVG-to-PDFKit; Security cũng ghi phải import PDFKit. Đây là mâu thuẫn thật trong corpus, không nên chọn một phía. Wiki đạt 1 điểm ở q11, flat/graph chỉ 0,5. Index có 22 topics, 38 dòng lint (không đồng nghĩa 38 mâu thuẫn thật). `out/index_costs.json` ghi 22 calls, 64.704/30.167 token, 177,8 s, 0,4311 USD; chỉ phản ánh lượt build ghi nhận, enrichment đã có cache.

## 5. Knowledge graph

Tổng 1.089 node, 3.947 cạnh, đối chiếu `out/graph.json` và `out/index_costs.json`.

| Lớp | Node / quan hệ | Số lượng |
|---|---|---|
| Deterministic | Page, Section, Symbol, Object | 110, 11, 266, 11 (398) |
| LLM | Feature, Value, Option, Method, Component, Library, Event, Mode | 208, 147, 132, 80, 48, 39, 22, 15 (691) |
| Deterministic | IN_SECTION, NEXT, LINKS_TO, MENTIONS, MEMBER_OF | 110, 95, 347, 434, 256 (1.242) |
| LLM | CONFIGURED_BY, REQUIRES, PART_OF, DEFAULT_IS | 314, 208, 158, 118 |
| LLM | INCOMPATIBLE_WITH, IGNORES, ALTERNATIVE_TO, REPLACED_BY | 35, 33, 33, 13 (tổng LLM: 912) |
| Derived | MENTIONED_IN, RELATED | 1.175, 618 (1.793) |

Log `out/graph_build_full.log` ghi 100 trang: 857 triple nhận, 0 sai ontology (0%), 0 sai evidence (0%) trong các mục được đếm. 55 triple còn lại từ cache của 10 trang; không có số liệu loại tương ứng, nên không suy rộng tỷ lệ này cho toàn corpus. MEMBER_OF đã giảm từ 415 xuống 256 sau khử cạnh trùng.

Ba triple hữu ích trong `out/triples.jsonl`: `view3d —INCOMPATIBLE_WITH→ map mode` (features-3d-view, q10); `PDF export —REQUIRES→ PDFKit` (integrations-third-party-libraries, một phía của q11); `deprecations —DEFAULT_IS→ at least six months notice` (about-deprecation-process, q18).

Triple sai lọt qua: `fitTo —DEFAULT_IS→ page` (features-pdf-export). Trang gốc ghi `page` là lựa chọn A4, còn khi không đặt fitTo thì dùng kích thước chart trên màn hình. Evidence có thật nhưng không chứng minh quan hệ DEFAULT_IS; lọc ontology/evidence chưa kiểm tra entailment.

## 6. GraphRAG

q11: seed gồm PDF export, export, Nexus và ba trang BM25. Với hops=2, hub=40, subgraph có 262 node, 562 cạnh, 65 trang. Các trang gold đều xuất hiện: features-pdf-export, about-security, integrations-third-party-libraries; còn có installing-upgrading và features-chart-export. Context dẫn 17 slug. Flat top-6 gồm third-party-libraries, security, architecture, graph-nexus, chart-export, pdf-export: cũng đủ 3/3 gold. Cả flat và graph đạt 0,5 do chọn phía PDFKit; graph chưa tận dụng được chứng cứ phủ định.

Đo offline khi bỏ hub cut-off: 422 node, 1.096 cạnh, 97 trang. Sau giới hạn MAX_FACTS/MAX_PAGES, context của q11 vẫn giống hệt (10.512 ký tự), nên mở rộng thêm không đem thêm chứng cứ vào generator ở câu này. Không gọi lại LLM để đo accuracy mới; không kết luận chất lượng tăng.

## 7. Benchmark

Bảng chính từ `out/benchmark.md` (25 câu × 6 hệ thống, 150 kết quả):

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 24% | 0% | 1.85 | 1.0 | 51 / 87 | 0.0010 | 0 |
| flat | 98% | 93% | 1.82 | 1.0 | 1004 / 57 | 0.0026 | 0 |
| agentic | 96% | 92% | 4.33 | 2.5 | 2417 / 154 | 0.0025 | 0 |
| wiki | 88% | 96% | 1.63 | 1.0 | 2568 / 67 | 0.0058 | 0 |
| graph | 90% | 93% | 1.58 | 1.0 | 2575 / 53 | 0.0057 | 0 |
| hybrid | 88% | 100% | 1.69 | 1.0 | 2673 / 57 | 0.0059 | 0 |

**Theo loại câu:** single_hop và multi_hop: flat/agentic đồng hạng 100%; aggregation: flat/graph 100% (q07, q21); conflict: wiki 100%, các hệ khác 50% (q11); cross_component và unanswerable: cả năm hệ có retrieval đạt 100% (q14, q24, q25). Dự đoán flat thua multi_hop/cross_component không được xác nhận; corpus có đủ thuật ngữ API để BM25 truy hồi tốt.

**Recall và accuracy:** hybrid có recall 100% nhưng accuracy 88%. q18 hybrid recall 1, score 0 vì bỏ qua thời hạn báo trước ít nhất sáu tháng. q11 flat/graph recall 1 nhưng score 0,5 do không nêu mâu thuẫn. Có trang gold không đảm bảo đoạn trích đủ hoặc model sử dụng đúng chứng cứ.

**Điểm hòa vốn:** lấy flat làm baseline, N = C_index/(C_flat − C_query), chỉ có nghiệm dương khi C_query < C_flat. Wiki: 0,4311/(0,0026−0,0058); graph: 0,8616/(0,0026−0,0057). Cả hai mẫu số âm, không có điểm hòa vốn theo chi phí đã ghi. Index graph ghi 100 calls, 132.884/59.586 token, 407,1 s (không tính lại 10 trang cache).

**Bootstrap ghép cặp (95%):** Ghép flat và graph theo 25 ID, lấy mẫu 25 ID có hoàn lại, dùng cùng mẫu cho cả hai hệ, lặp 1.000 lần (NumPy RNG seed 42). Chênh lệch accuracy quan sát flat − graph = +8 điểm phần trăm (98% − 90%); khoảng phân vị 2,5%–97,5% = [+2; +16] điểm phần trăm. Khoảng không chứa 0, ủng hộ flat trên bộ câu hỏi này, không khẳng định ưu thế trên mọi corpus.

**Kiểm tra tay 5 câu khác nhau đã lưu** (đối chiếu expected và tài liệu gốc):

| Câu / hệ | Nhận xét | Điểm tay / judge |
|---|---|---|
| q01 / flat | Đúng GraphNexus.webGLSupport() | 1 / 1 |
| q11 / flat | Chỉ nêu PDFKit, thiếu mâu thuẫn | 0,5 / 0,5 |
| q14 / flat | Nêu mọi thay đổi JS áp dụng giống hệt cho React, dẫn đúng Migration Guide | 1 / 1 |
| q18 / hybrid | Có ý future major release nhưng sai về notice; chỉ đúng một phần | 0,5 / 0 |
| q24 / agentic | Từ chối khi docs không có giá license | 1 / 1 |

Đồng ý judge 4/5 (80%) trên 5 ID khác nhau: q01, q11, q14, q18, q24. Judge dùng cùng model với generator có thể thiên lệch theo cách diễn đạt và mức độ nghiêm khắc. Giới hạn: 25 câu, mỗi hệ/câu một kết quả cuối, chưa đo biến thiên nhiều lần; giá strong 2/10, fast 0,1/0,5 USD/triệu token trùng cấu hình mặc định, chưa xác minh hóa đơn thực tế. Cache có replay latency; chi phí index ghi nhận chưa bao gồm đầy đủ các lượt tạo cache trước đó. Test offline trên bản sao: 20/20 pass.

## 8. Khuyến nghị

Với bộ tài liệu SDK tương tự, tôi chọn Flat RAG với heading chunks và BM25 làm baseline triển khai vì accuracy 98%, latency 1,82 s và chi phí 0,0026 USD/câu. Tôi bổ sung compiled wiki để kiểm tra mâu thuẫn như q11, thay vì dùng wiki cho mọi câu. GraphRAG phù hợp với nhu cầu khám phá quan hệ API, nhưng cần cải thiện kiểm tra entailment và xếp hạng chứng cứ trước khi triển khai rộng. Agentic nên dành cho câu thiếu chứng cứ, tránh gọi thêm model khi truy hồi một lần đã đủ.
