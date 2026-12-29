import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.io.*;
import java.nio.file.*;

public class DecompileMany extends GhidraScript {
    public void run() throws Exception {
        String in = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/decompile_addrs.txt";
        String out = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/decomp_all.txt";
        DecompInterface ifc = new DecompInterface();
        ifc.toggleCCode(true);
        ifc.toggleSyntaxTree(true);
        ifc.openProgram(currentProgram);
        StringBuilder sb = new StringBuilder();
        int ok = 0, fail = 0;
        for (String raw : Files.readAllLines(Paths.get(in))) {
            String a = raw.trim();
            if (a.isEmpty()) continue;
            long off = (a.startsWith("0x") || a.startsWith("0X"))
                    ? Long.decode(a) : Long.parseUnsignedLong(a, 16);
            Address addr = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(off);
            Function f = getFunctionAt(addr);
            if (f == null) { sb.append("/* no function at ").append(a).append(" */\n"); fail++; continue; }
            sb.append("\n/***************************************\n * ").append(f.getName())
              .append(" @ ").append(addr).append("\n ***************************************/\n");
            DecompileResults res = ifc.decompileFunction(f, 120, monitor);
            if (res != null && res.decompileCompleted()) {
                sb.append(res.getDecompiledFunction().getC()); ok++;
            } else {
                sb.append("/* decompile failed: ").append(res == null ? "null" : res.getErrorMessage()).append(" */\n");
                fail++;
            }
        }
        FileWriter fw = new FileWriter(out); fw.write(sb.toString()); fw.close();
        println("wrote " + out + " ok=" + ok + " fail=" + fail + " chars=" + sb.length());
    }
}
