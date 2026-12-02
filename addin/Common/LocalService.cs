using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Text;

namespace LocalAddinCommon
{
    /// <summary>
    /// Client for the local OCR/translation service on 127.0.0.1:26610.
    /// The addins use this class to talk to the service and to start it when
    /// it is not running.
    /// </summary>
    static class LocalService
    {
        const string BaseUrl = "http://127.0.0.1:26610";
        static readonly object startLock = new object();

        /// <summary>
        /// Directory containing start.vbs and the service folder. The install
        /// script writes service_root.txt next to the addin DLL; without that
        /// file the default per-user install location is used.
        /// </summary>
        static string ServiceRoot()
        {
            try
            {
                string dir = Path.GetDirectoryName(typeof(LocalService).Assembly.Location);
                string file = Path.Combine(dir, "service_root.txt");
                if (File.Exists(file))
                {
                    string value = File.ReadAllText(file, Encoding.UTF8).Trim();
                    if (value.Length > 0) return value;
                }
            }
            catch { }
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "zdsr-local-ocr");
        }

        public static bool Healthy()
        {
            // A local connection is occasionally reset; do not treat one
            // failed probe as "the service is not running".
            for (int i = 0; i < 3; i++)
                if (HealthyOnce()) return true;
            return false;
        }

        static bool HealthyOnce()
        {
            try
            {
                var request = (HttpWebRequest)WebRequest.Create(BaseUrl + "/health");
                request.Proxy = null;
                request.Timeout = 1000;
                using (var response = (HttpWebResponse)request.GetResponse())
                    return response.StatusCode == HttpStatusCode.OK;
            }
            catch { return false; }
        }

        /// <summary>
        /// Start the service with start.vbs when it is not running. Waits up
        /// to waitSeconds seconds for the service to become healthy.
        /// </summary>
        public static bool EnsureRunning(int waitSeconds)
        {
            if (Healthy()) return true;
            lock (startLock)
            {
                if (Healthy()) return true;
                try
                {
                    string vbs = Path.Combine(ServiceRoot(), "start.vbs");
                    if (!File.Exists(vbs)) return false;
                    Process.Start(new ProcessStartInfo("wscript.exe", "\"" + vbs + "\"")
                    {
                        UseShellExecute = false,
                        CreateNoWindow = true
                    });
                }
                catch { return false; }

                for (int i = 0; i < waitSeconds * 4; i++)
                {
                    System.Threading.Thread.Sleep(250);
                    if (Healthy()) return true;
                }
                return false;
            }
        }

        /// <summary>
        /// Post a request. A connection that fails before any response is
        /// retried up to three times.
        /// </summary>
        public static string Post(string pathAndQuery, byte[] body, string contentType, int timeoutMs)
        {
            for (int i = 0; ; i++)
            {
                try { return PostOnce(pathAndQuery, body, contentType, timeoutMs); }
                catch (WebException e) when (e.Response == null && e.Status != WebExceptionStatus.Timeout && i < 2) { }
            }
        }

        static string PostOnce(string pathAndQuery, byte[] body, string contentType, int timeoutMs)
        {
            var request = (HttpWebRequest)WebRequest.Create(BaseUrl + pathAndQuery);
            request.Proxy = null;
            request.Method = "POST";
            request.ContentType = contentType;
            request.Timeout = timeoutMs;
            request.ReadWriteTimeout = timeoutMs;
            request.ContentLength = body.Length;
            using (var stream = request.GetRequestStream())
                stream.Write(body, 0, body.Length);
            try
            {
                using (var response = (HttpWebResponse)request.GetResponse())
                using (var reader = new StreamReader(response.GetResponseStream(), Encoding.UTF8))
                    return reader.ReadToEnd();
            }
            catch (WebException e) when (e.Response != null)
            {
                using (var reader = new StreamReader(e.Response.GetResponseStream(), Encoding.UTF8))
                    throw new Exception(reader.ReadToEnd());
            }
        }
    }
}
