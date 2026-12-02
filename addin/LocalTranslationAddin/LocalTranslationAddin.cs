using System;
using System.Collections.Generic;
using System.Text;
using LocalAddinCommon;
using ZDSR.TranslationAddin;

namespace LocalTranslationAddin
{
    /// <summary>
    /// ZDSR translation addin that forwards text to the local service. The
    /// text never leaves the machine.
    /// </summary>
    public class LocalTranslationAddin : ITranslationAddin
    {
        string ITranslationAddin.Name => "本地翻译";

        int ITranslationAddin.Initial()
        {
            System.Threading.ThreadPool.QueueUserWorkItem(_ => LocalService.EnsureRunning(30));
            return 1;
        }

        List<Lang> ITranslationAddin.GetSupportedLanguages()
        {
            return new List<Lang> {
                Lang.AUTO, Lang.CHS, Lang.CHT, Lang.ENG, Lang.JPN, Lang.KOR, Lang.FRA, Lang.DEU,
                Lang.RUS, Lang.ESN, Lang.PTG, Lang.ITA, Lang.TH, Lang.TRK, Lang.PLK
            };
        }

        string ITranslationAddin.Translate(Lang src, Lang dest, string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return text;
            try
            {
                if (!LocalService.EnsureRunning(30))
                    return "本地翻译服务未启动，请确认本地服务已安装并启动。";
                // Long text is split into chunks by the service; allow enough
                // time for the whole request to finish.
                return LocalService.Post(
                    "/translate?src=" + src + "&dst=" + dest,
                    Encoding.UTF8.GetBytes(text), "text/plain; charset=utf-8", 180000);
            }
            catch (Exception e)
            {
                return "本地翻译出错：" + e.Message;
            }
        }
    }
}
