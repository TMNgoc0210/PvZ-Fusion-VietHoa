# Việt hóa Plants vs. Zombies Fusion 4.2

**Phiên bản 1.0.0** · dành cho **PvZ Fusion 4.2 (PC, Windows)**, bản tiếng Trung gốc hoặc bản tiếng Anh Hotfix 4.

Vietnamese fan translation patch for PvZ Fusion 4.2. The installer contains only binary deltas, not the game.

## Tải về

Vào trang [Releases](../../releases/latest) và tải **`PvZ_Fusion_4.2_VietHoa_v1.0.0_Setup.exe`**. Chỉ cần đúng một file này.

Nên kiểm tra SHA-256 của file với giá trị ghi trên trang phát hành:

```powershell
Get-FileHash .\PvZ_Fusion_4.2_VietHoa_v1.0.0_Setup.exe -Algorithm SHA256
```

## Đã dịch những gì

- Menu, cài đặt, phím tắt, hướng dẫn, gợi ý trong màn, thông báo, mô tả trong Niên giám (Almanac).
  Tổng cộng 6.775 chuỗi văn bản, 1.189 chuỗi giao diện và 3.784 chuỗi trong mã game.
- Font chữ của game được bổ sung đầy đủ dấu tiếng Việt.
- **Giữ nguyên tiếng Anh**: tên cây, zombie, boss, tên riêng các chế độ chơi (xem [bảng thuật ngữ](translations/GLOSSARY.md)).
- Màn chơi tùy chỉnh (Level Editor) giữ tên cổng/nút tiếng Anh để tương thích với màn của cộng đồng.
  Bảng điều khiển gỡ lỗi (F8) giữ tiếng Anh.

## Yêu cầu

- Windows 10/11 64-bit (có sẵn .NET Framework 4). Không cần mạng.
- Đã có game **PvZ Fusion 4.2** bản PC, một trong hai bản:
  - bản tiếng Trung gốc 4.2 (từ trang chính thức của tác giả 蓝飘飘fly trên Bilibili), hoặc
  - bản đã cài bản dịch tiếng Anh **Hotfix 4** của [Tproplay](https://github.com/Tproplay/Pvz-Fusion-Translation-Lite).
- Ổ chứa game còn trống ít nhất 1,2 GB.

Bản khác (4.1, 4.3...) hoặc game đã cài mod khác sẽ bị bộ cài từ chối; game không bị sửa.

## Cài đặt

1. Đóng game.
2. Chạy `PvZ_Fusion_4.2_VietHoa_v1.0.0_Setup.exe`.
3. Bộ cài **tự tìm thư mục game** (thư mục có `PlantsVsZombiesRH.exe`):
   - nếu chép file EXE vào ngay thư mục game, bộ cài dùng luôn thư mục đó;
   - nếu không, nó tìm trong Desktop, Downloads, Documents và các ổ đĩa. Tìm thấy nhiều bản thì gõ số để chọn;
   - không tìm thấy thì một cửa sổ chọn thư mục sẽ mở ra.
4. Chọn **1 (Cài tiếng Việt)**. Chờ 1–3 phút đến khi thấy `ĐÃ CÀI XONG`.

Bộ cài kiểm tra SHA-256 của game trước khi cài, sao lưu 2 tệp gốc vào thư mục `VietHoa_SaoLuu`
trong thư mục game, rồi kiểm tra lại toàn bộ nội dung sau khi cài.

> Windows SmartScreen hoặc phần mềm diệt virus có thể cảnh báo vì bộ cài chưa có chữ ký số.
> Hãy so SHA-256 với trang phát hành trước khi chạy.

## Sử dụng

- Mở `PlantsVsZombiesRH.exe` như bình thường để chơi bản tiếng Việt.
- Save game không bị thay đổi, nằm tại `%USERPROFILE%\AppData\LocalLow\LanPiaoPiao\PlantsVsZombiesRH`.
- **Gỡ tiếng Việt**: chạy lại bộ cài, chọn **2**. Game trở về đúng bản trước khi cài (tiếng Trung hoặc tiếng Anh).
  Đừng xóa thư mục `VietHoa_SaoLuu` nếu còn muốn gỡ.
- **Kiểm tra trạng thái**: chạy lại bộ cài, chọn **3**.

Dòng lệnh (tùy chọn):

```bat
PvZ_Fusion_4.2_VietHoa_v1.0.0_Setup.exe --install   --game "D:\Games\PvZ Fusion" --yes
PvZ_Fusion_4.2_VietHoa_v1.0.0_Setup.exe --uninstall --game "D:\Games\PvZ Fusion" --yes
PvZ_Fusion_4.2_VietHoa_v1.0.0_Setup.exe --check     --game "D:\Games\PvZ Fusion" --yes
```

### Lỗi thường gặp

| Thông báo | Cách xử lý |
|---|---|
| Game đang chạy | Đóng game (kiểm tra Task Manager) rồi chạy lại |
| ... không khớp bản 4.2 gốc hoặc tiếng Anh Hotfix 4 | Game không đúng phiên bản hoặc đã cài mod khác. Cài lại game 4.2 gốc |
| Cần trống ít nhất 1,2 GB | Giải phóng dung lượng ổ chứa game |
| Không tìm thấy PlantsVsZombiesRH.exe | Chọn đúng thư mục chứa file đó |

## Cách hoạt động

Bản Việt hóa chỉ thay 2 tệp của game: `data.unity3d` (văn bản, giao diện, font) và
`global-metadata.dat` (chuỗi trong mã game). Bộ cài chứa các **delta** (phần khác biệt) tạo bằng
[`tools/delta.py`](tools/delta.py) và áp chúng lên tệp của chính game bạn; phần dữ liệu không đổi
(hình ảnh, âm thanh) được chép từ game của bạn. Vì vậy repo và bộ cài **không chứa dữ liệu game**.

## Build từ mã nguồn (cho người phát triển)

Cấu trúc thư mục cần có (cạnh nhau):

```
PVZ_FUSION_ENGLISH_PATCH/EnglishGame/      game 4.2 + tiếng Anh Hotfix 4
PVZ_FUSION_ENGLISH_PATCH/OriginalFiles/    2 tệp gốc tiếng Trung 4.2
PVZ_FUSION_ULTIMATE/Tools/python-deps/     UnityPy, fontTools, lz4
PVZ_FUSION_VIETNAMESE_PATCH/               repo này (tools/deps: TypeTreeGeneratorAPI)
```

```bat
cd tools
python build.py      :: dựng bản tiếng Việt vào work/build và VietnameseGame/
python package.py    :: tạo delta, biên dịch release/PvZ_Fusion_4.2_VietHoa_v<ver>_Setup.exe (.NET csc)
```

Bản dịch nằm trong `translations/` (`text.json`, `ui.json`, `metadata.json`). Phiên bản bộ cài khai báo ở
`Version` trong [`tools/installer/CaiDatVietHoa.cs`](tools/installer/CaiDatVietHoa.cs).

## Ghi công và miễn trừ

- PvZ Fusion do 蓝飘飘fly (LanPiaoPiao) phát triển. Nguồn chính thức duy nhất là trang Bilibili của tác giả.
- Bản dịch tiếng Anh gốc: [Tproplay/Pvz-Fusion-Translation-Lite](https://github.com/Tproplay/Pvz-Fusion-Translation-Lite).
  Bản Việt hóa dịch từ bản tiếng Anh Hotfix 4.
- Plants vs. Zombies là thương hiệu của PopCap Games / Electronic Arts. Dự án này là bản dịch của người hâm mộ,
  phi thương mại, không liên kết với các bên trên. Không phát hành lại game; hãy tải game từ nguồn chính thức.

## Lịch sử phiên bản

- **1.0.0** (2026-12-07): bản đầu tiên. Bộ cài một file, hỗ trợ game 4.2 tiếng Trung gốc và tiếng Anh Hotfix 4,
  tự tìm thư mục game, sao lưu và gỡ cài đặt.
