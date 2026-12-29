import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import java.io.*;
import java.nio.file.*;
import java.util.*;

public class RenameFunctions extends GhidraScript {
    public void run() throws Exception {
        String tsv = "/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/function_names.tsv";
        if (getScriptArgs().length > 0) tsv = getScriptArgs()[0];
        AddressSpace sp = currentProgram.getAddressFactory().getDefaultAddressSpace();
        FunctionManager fm = currentProgram.getFunctionManager();
        StringBuilder sb = new StringBuilder();
        for (String line : Files.readAllLines(Paths.get(tsv))) {
            line = line.trim();
            if (line.isEmpty() || line.startsWith("#")) continue;
            String[] parts = line.split("\\t");
            if (parts.length < 2) continue;
            long addr = Long.decode(parts[0]);
            String name = parts[1].trim();
            Address a = sp.getAddress(addr);
            Function f = fm.getFunctionAt(a);
            if (f == null) f = fm.getFunctionContaining(a);
            if (f == null) {
                sb.append("MISSING ").append(parts[0]).append(' ').append(name).append('\n');
                continue;
            }
            String old = f.getName();
            f.setName(name, SourceType.USER_DEFINED);
            sb.append(old).append(" -> ").append(name)
              .append(" @ ").append(f.getEntryPoint()).append('\n');
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/renamed_functions.txt");
        fw.write(sb.toString()); fw.close();
        println(sb.toString());
    }
}
