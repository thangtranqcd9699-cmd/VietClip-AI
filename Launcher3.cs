using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
class VietClip3 {
 [STAThread] static void Main(){
  var dir=AppDomain.CurrentDomain.BaseDirectory;
  var py=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),@".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe");
  try {
   var si=new ProcessStartInfo(File.Exists(py)?py:"python.exe","-X utf8 desktop3.py");
   si.WorkingDirectory=dir;
   si.UseShellExecute=false;
   si.CreateNoWindow=true;
   si.RedirectStandardError=true;
   si.StandardErrorEncoding=System.Text.Encoding.UTF8;
   using(var p=Process.Start(si)){
    var err=p.StandardError.ReadToEnd();
    p.WaitForExit();
    if(p.ExitCode!=0) MessageBox.Show(err.Length>0?err.Substring(Math.Max(0,err.Length-900)):"VietClip không thể khởi động.","VietClip");
   }
  } catch(Exception e){MessageBox.Show(e.Message,"VietClip");}
 }
}
