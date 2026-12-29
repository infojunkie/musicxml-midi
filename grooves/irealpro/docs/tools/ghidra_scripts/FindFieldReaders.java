import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.scalar.Scalar;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.util.*;

public class FindFieldReaders extends GhidraScript {
    public void run() throws Exception {
        long o1 = Long.decode(getScriptArgs()[0]);
        long o2 = Long.decode(getScriptArgs()[1]);
        FunctionManager fm = currentProgram.getFunctionManager();
        Map<Function, Set<Long>> reads = new HashMap<>();
        InstructionIterator it = currentProgram.getListing().getInstructions(true);
        while (it.hasNext()) {
            Instruction insn = it.next();
            String m = insn.getMnemonicString().toUpperCase();
            if (!(m.startsWith("MOV") || m.startsWith("LEA"))) continue;
            Function f = fm.getFunctionContaining(insn.getAddress());
            if (f == null) continue;
            // Look for a memory operand [reg + off] as a source (operand >=1).
            for (int opi = 1; opi < insn.getNumOperands(); opi++) {
                Object[] objs = insn.getOpObjects(opi);
                boolean hasDisp = false; long disp = -1;
                for (Object o : objs) if (o instanceof Scalar) { disp = ((Scalar)o).getUnsignedValue(); hasDisp = true; }
                if (hasDisp && (disp == o1 || disp == o2)) {
                    reads.computeIfAbsent(f, k -> new HashSet<>()).add(disp);
                }
            }
        }
        StringBuilder sb = new StringBuilder();
        for (Map.Entry<Function, Set<Long>> e : reads.entrySet()) {
            if (!(e.getValue().contains(o1) && e.getValue().contains(o2))) continue;
            Function f = e.getKey();
            boolean lookup = false;
            InstructionIterator fi = currentProgram.getListing().getInstructions(f.getBody(), true);
            while (fi.hasNext()) {
                Instruction i = fi.next();
                if (i.getMnemonicString().equalsIgnoreCase("CALL")) {
                    Address t = i.getFlows().length > 0 ? i.getFlows()[0] : null;
                    if (t != null) {
                        Function callee = fm.getFunctionAt(t);
                        if (callee != null && (callee.getName().contains("100140") ||
                                                callee.getName().contains("10015c3e0")))
                            lookup = true;
                    }
                }
            }
            if (lookup)
                sb.append(f.getName()).append(" @ ").append(f.getEntryPoint()).append('\n');
        }
        FileWriter fw = new FileWriter("/home/kratib/src/infojunkie/musicxml-midi/grooves/irealpro/docs/tools/field_readers.txt");
        fw.write(sb.toString()); fw.close();
        println("wrote field_readers.txt functions=" + sb.toString().split("\n").length);
    }
}
