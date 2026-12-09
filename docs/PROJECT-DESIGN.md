# TextureTrack

AI Infra 与底层算法，统计不变量。共同采样、真实对位发件、档案独立处理。

### 功能模块

| 模块 | 输入及输出 | 职责 | 代码 | 测试 |
|---|---|---|---|---|
| M1 四相统计 | 共同读数、质量权与残余 | 精确相位变换、率规和分组累计 | `texture_track/signal/quadrature.py` `texture_track/signal/power.py` | `tests/test_signal.py` |
| M2 实装工单 | 试装目录、工单、真实对位 | 对位读入、选择当前卡口、应答与刊出 | `texture_track/bench/contract.py` `texture_track/bench/terminal.py` `texture_track/bench/inspection.py` | `tests/test_workshop.py` `tests/test_lines.py` |
| M3 刊件档案 | 轮廓修订、实装、刊件 | 事务、见证锁定和复查 | `texture_track/ledger/database.py` `texture_track/ledger/readback.py` `texture_track/ledger/verification.py` | `tests/test_ledger.py` |

| ID | 输入 | 预期结果 | 处理位置 | 测试 |
|---|---|---|---|---|
| TRAP-60 | 共采读数拆权、重排或共同换相位 | 各频带统计不变，方向偏差区分实际转轴 | `texture_track/signal/power.py` | `tests/test_signal.py::TestSignal::test_rebin_and_common_phase_preserve_cross_totals` |
| TRAP-31 | 12 位小数和重量处于大档的工单 | 率规文本与归档可重读的数据一致 | `texture_track/signal/power.py` | `tests/test_signal.py::TestSignal::test_exact_gain_forms_survive_normalization` |
| TRAP-57 | 同一实装观测给两个工单 | 只留首个绑定，后一个可换新实测 | `texture_track/ledger/database.py` | `tests/test_ledger.py::TestLedger::test_duplicate_witness_rolls_back_second_installation` |
| TRAP-58 | 边界合法行后超长帧再接合法行 | 只拒绝超长帧，保留后续应答 | `texture_track/protocol.py` | `tests/test_lines.py::TestLines::test_full_frame_oversize_then_valid` |
| TRAP-56 | 截断 UTF-8 序列后跟进有效实装 | 拒绝当前行并继续读下一行 | `texture_track/protocol.py` | `tests/test_lines.py::TestLines::test_incomplete_utf8_resynchronizes` |
