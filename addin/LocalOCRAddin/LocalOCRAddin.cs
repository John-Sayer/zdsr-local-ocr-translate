using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using LocalAddinCommon;
using ZDSR.OCRAddin;

namespace LocalOCRAddin
{
    /// <summary>
    /// ZDSR OCR addin that sends the captured image to the local service.
    /// The service returns one line per detected text line together with its
    /// bounding box.
    /// </summary>
    public class LocalOCRAddin : IOCRAddin
    {
        // Each subtype is available in a filtered and an unfiltered variant so
        // the user can compare the result. Filter rules are described in
        // filter.txt next to the service configuration.
        static readonly string[] typeNames = {
            "过滤", "不过滤", "翻译成中文 过滤", "翻译成中文 不过滤"
        };
        static readonly string[] typeQuery = {
            "filter=1",
            "filter=0",
            "filter=1&translate=CHS",
            "filter=0&translate=CHS"
        };
        int type = 0;

        string IOCRAddin.Name => "本地OCR";

        string IOCRAddin.Type => typeNames[type];

        int IOCRAddin.Initial()
        {
            // Start the service in the background so ZDSR startup is not
            // blocked while Python and the OCR models load.
            System.Threading.ThreadPool.QueueUserWorkItem(_ => LocalService.EnsureRunning(30));
            return 1;
        }

        string IOCRAddin.ChangeType(bool bReset)
        {
            type = bReset ? 0 : (type + 1) % typeNames.Length;
            return typeNames[type];
        }

        OCRResult IOCRAddin.OCR(Image img, bool bNeedRect)
        {
            var result = new OCRResult();
            try
            {
                if (!LocalService.EnsureRunning(30))
                    return Message(result, "本地 OCR 服务未启动，请确认本地服务已安装并启动。");

                // Send BMP instead of PNG: at 2560x1440, PNG encoding takes
                // about 110 ms and decoding about 40 ms, while BMP takes about
                // 8 ms and 6 ms. The image stays in local memory.
                byte[] image;
                using (var stream = new MemoryStream())
                {
                    img.Save(stream, ImageFormat.Bmp);
                    image = stream.ToArray();
                }

                string tsv = LocalService.Post(
                    "/ocr?fmt=tsv&" + typeQuery[type], image, "image/bmp", 30000);
                foreach (string row in tsv.Split('\n'))
                {
                    string[] fields = row.TrimEnd('\r').Split(new[] { '\t' }, 5);
                    if (fields.Length < 5 || fields[4].Trim().Length == 0) continue;
                    var line = new OCRLine(false);
                    line.line = fields[4];
                    line.lineRect = new Rectangle(
                        int.Parse(fields[0]), int.Parse(fields[1]),
                        int.Parse(fields[2]), int.Parse(fields[3]));
                    result.ocrLines.Add(line);
                }
            }
            catch (Exception e)
            {
                return Message(result, "本地 OCR 出错：" + e.Message);
            }
            return result;
        }

        static OCRResult Message(OCRResult result, string text)
        {
            var line = new OCRLine(false);
            line.line = text;
            line.lineRect = new Rectangle(0, 0, 1, 1);
            result.ocrLines.Add(line);
            return result;
        }
    }
}
